#![windows_subsystem = "windows"]
// Tolk owns the visible window. The companion retains the existing Windows
// input integration and the single, native AVX2 model for the entire session.
use serde_json::{json, Value};
use std::{
    borrow::Cow,
    env,
    io::{BufRead, BufReader, Write},
    os::windows::process::CommandExt,
    path::PathBuf,
    process::{self, Command, Stdio},
    sync::mpsc,
    thread,
    time::Duration,
};
use tao::{
    dpi::LogicalSize,
    event::{Event, WindowEvent},
    event_loop::{ControlFlow, EventLoopBuilder, EventLoopProxy, EventLoopWindowTarget},
    platform::windows::{IconExtWindows, WindowBuilderExtWindows, WindowExtWindows},
    window::{Icon, Window, WindowBuilder},
};
use windows_sys::Win32::UI::WindowsAndMessaging::{MessageBoxW, MB_ICONERROR, MB_OK};
use wry::{http::Response, NewWindowResponse, WebContext, WebView, WebViewBuilder};

const HTML: &[u8] = include_bytes!("../ui/pearl.html");
enum Msg {
    Data(Value),
    Ui(u64, Value),
    End(i32),
    Timeout(u64),
}
struct Panel {
    view: WebView,
    window: Window,
    _context: WebContext,
    ready: bool,
}
fn error(msg: &str) {
    let s: Vec<u16> = msg.encode_utf16().chain([0]).collect();
    unsafe {
        MessageBoxW(
            std::ptr::null_mut(),
            s.as_ptr(),
            windows_sys::w!("Tolk"),
            MB_ICONERROR | MB_OK,
        );
    }
}
fn local(url: &str) -> bool {
    matches!(
        url.split('#').next(),
        Some(
            "http://pearl.localhost/"
                | "https://pearl.localhost/"
                | "pearl://localhost/"
                | "pearl://localhost"
        )
    )
}
fn panel(
    target: &EventLoopWindowTarget<Msg>,
    proxy: EventLoopProxy<Msg>,
    generation: u64,
    smoke: bool,
) -> Result<Panel, Box<dyn std::error::Error>> {
    let icon = Icon::from_resource(1, None).ok();
    let area = target
        .primary_monitor()
        .map(|m| m.size().to_logical::<f64>(m.scale_factor()))
        .unwrap_or(LogicalSize::new(1366., 900.));
    let size = LogicalSize::new(
        (area.width - 70.).clamp(470., 1180.),
        (area.height - 110.).clamp(440., 890.),
    );
    let window = WindowBuilder::new()
        .with_title("Tolk")
        .with_visible(false)
        .with_window_icon(icon.clone())
        .with_taskbar_icon(icon)
        .with_inner_size(size)
        .with_min_inner_size(LogicalSize::new(398., 425.))
        .build(target)?;
    if let Some(m) = window.current_monitor() {
        let s = m.size();
        let origin = m.position();
        let a = window.outer_size();
        window.set_outer_position(tao::dpi::PhysicalPosition::new(
            origin.x + (s.width.saturating_sub(a.width) / 2) as i32,
            origin.y + (s.height.saturating_sub(a.height) / 2) as i32,
        ));
    }
    let base = PathBuf::from(
        env::var_os("LOCALAPPDATA").unwrap_or_else(|| env::temp_dir().into_os_string()),
    )
    .join("Tolk")
    .join("PearlView");
    let mut ctx = WebContext::new(Some(base));
    let wv=WebViewBuilder::new_with_web_context(&mut ctx).with_incognito(true).with_devtools(false)
  .with_custom_protocol("pearl".into(),|_,req|{
   let ok=req.uri().path()=="/" && req.method()=="GET";
   Response::builder().status(if ok{200}else{404})
    .header("Content-Type","text/html; charset=utf-8").header("Cache-Control","no-store")
    .header("Content-Security-Policy","default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; font-src data:; connect-src 'none'; base-uri 'none'; frame-src 'none'; form-action 'none'; object-src 'none'")
    .body(Cow::Borrowed(if ok{HTML}else{&[] as &[u8]})).unwrap()
  })
  .with_navigation_handler(|s|local(&s))
  .with_new_window_req_handler(|_,_|NewWindowResponse::Deny)
  .with_ipc_handler(move|req|{
    let body=req.body();
    if body.len()>8*1024*1024 || !local(&req.uri().to_string()){return}
    if body.len()>12288 && !body.contains("\"op\":\"saveCard\""){return}
    if let Ok(v)=serde_json::from_str::<Value>(body){
      if v["op"].as_str()!=Some("saveCard") && body.len()>12288 {return}
      let _=proxy.send_event(Msg::Ui(generation,v));
    }
  })
  .with_initialization_script(if !smoke{"window.pearlTest=false;"}else if generation==1{"window.pearlTest=1;"}else{"window.pearlTest=2;"})
  .with_url("pearl://localhost/").build(&window)?;
    Ok(Panel {
        view: wv,
        window,
        _context: ctx,
        ready: false,
    })
}
fn main() {
    let args: Vec<_> = env::args_os().skip(1).collect();
    let smoke = args.iter().any(|a| a == "--self-test");
    let minimized = args.iter().any(|a| a == "--minimized");
    let exe = env::current_exe().unwrap();
    let dir = exe.parent().unwrap();
    let events = EventLoopBuilder::<Msg>::with_user_event().build();
    let mut cmd = Command::new(dir.join("TolkRuntime.exe"));
    cmd.current_dir(dir)
        .creation_flags(0x08000000)
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        .arg("--pearl-child")
        .env("TOLK_PARENT", process::id().to_string());
    if minimized {
        cmd.arg("--minimized");
    }
    if smoke {
        cmd.arg("--self-test");
    }
    if args.iter().any(|a| a == "--classic") {
        cmd.arg("--classic");
    }
    let mut child = match cmd.spawn() {
        Ok(c) => c,
        Err(_) => {
            if !smoke {
                error("Не удалось запустить TolkRuntime.exe. Распакуйте все файлы приложения в одну папку.")
            }
            process::exit(2)
        }
    };
    let mut input = child.stdin.take().unwrap();
    let output = child.stdout.take().unwrap();
    let (tx, rx) = mpsc::channel::<Value>();
    thread::spawn(move || {
        for v in rx {
            if writeln!(input, "{v}").is_err() {
                break;
            }
        }
    });
    let p = events.create_proxy();
    thread::spawn(move || {
        for line in BufReader::new(output).lines().map_while(Result::ok) {
            if let Ok(v) = serde_json::from_str::<Value>(&line) {
                if p.send_event(Msg::Data(v)).is_err() {
                    break;
                }
            }
        }
        let code = child.wait().ok().and_then(|s| s.code()).unwrap_or(1);
        let _ = p.send_event(Msg::End(code));
    });
    let mut active: Option<Panel> = None;
    let mut gen = 0;
    let mut classic = false;
    let proxy = events.create_proxy();
    if smoke {
        let pp = proxy.clone();
        thread::spawn(move || {
            thread::sleep(Duration::from_secs(30));
            let _ = pp.send_event(Msg::Timeout(0));
        });
    }
    events.run(move|e,target,flow|{
  *flow=ControlFlow::Wait;
  match e {
   Event::UserEvent(Msg::Data(data))=>{
    if data["event"]=="open"{
     if let Some(ref a)=active{
      if !smoke {a.window.set_minimized(false);a.window.set_focus();}
     }else if !classic{
      gen+=1;
      match panel(target,proxy.clone(),gen,smoke){
       Ok(a)=>{
        let _=tx.send(json!({"op":"window","handle":a.window.hwnd()}));
        active=Some(a);
        let pp=proxy.clone();let g=gen;
        thread::spawn(move||{thread::sleep(Duration::from_secs(10));let _=pp.send_event(Msg::Timeout(g));});
       }
       Err(_)=>{if smoke{process::exit(21)}classic=true;let _=tx.send(json!({"op":"classic"}));}
      }
     }
    }else if let Some(ref a)=active{
      if data["generation"].as_u64()==Some(gen){
        let _=a.view.evaluate_script(&format!("window.receive({data})"));
      }
    }
   }
   Event::UserEvent(Msg::Ui(g,mut v)) if g==gen && active.is_some()=>{
    match v["op"].as_str().unwrap_or(""){
     "theme"=>{if let Some(ref a)=active {
       let theme=match v["value"].as_str(){
          Some("dark")=>Some(tao::window::Theme::Dark),
          Some("light")=>Some(tao::window::Theme::Light),
          _=>None,
       };
       a.window.set_theme(theme);
     }}
     "ready"=>{let a=active.as_mut().unwrap();a.ready=true;if !smoke{a.window.set_visible(true);a.window.set_focus();let _=a.view.focus();}}
     "state"|"set"|"word"|"action"|"saveCard"|"preview"|"suggest"|"guard"=>{
       if v["id"].as_u64().is_some(){v["generation"]=json!(gen);let _=tx.send(v);}
     }
     "tested" if smoke=>{
        if gen==1 && v["code"]==0 {
            active=None;
            let _=tx.send(json!({"op":"window","handle":0}));
            let _=proxy.send_event(Msg::Data(json!({"event":"open"})));
        } else {
            let _=tx.send(json!({"op":"tested","code":v["code"]}));
        }
     }
     _=>{}
    }
   }
   Event::WindowEvent{window_id,event:WindowEvent::CloseRequested,..} if active.as_ref().is_some_and(|a|a.window.id()==window_id)=>{
    active=None;let _=tx.send(json!({"op":"window","handle":0}));
   }
   Event::UserEvent(Msg::Timeout(g))=>{
    if g==0&&smoke{process::exit(22)}
    if gen==g&&active.as_ref().is_some_and(|a|!a.ready){
     if smoke{process::exit(23)}
     active=None;classic=true;let _=tx.send(json!({"op":"classic"}));
    }
   }
   Event::UserEvent(Msg::End(code))=>{
    if code!=0{if !smoke{error("Tolk завершил работу с ошибкой. Проверьте комплектность файлов и поддержку AVX2.")}process::exit(code)}
    *flow=ControlFlow::Exit;
   }
   _=>{}
  }
 });
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn origin() {
        assert!(local("http://pearl.localhost/#fix"));
        assert!(!local("http://pearl.localhost.evil/"));
        assert!(!local("file:///C:/test"));
    }
}
