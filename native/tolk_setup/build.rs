fn main() {
    println!("cargo:rerun-if-changed=../../tolk.ico");
    winresource::WindowsResource::new()
        .set_icon("../../tolk.ico")
        .set("ProductName", "Tolk")
        .set("FileDescription", "Tolk Pearl Setup")
        .compile()
        .unwrap();
}
