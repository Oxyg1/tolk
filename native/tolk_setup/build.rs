fn main() {
    println!("cargo:rerun-if-changed=../../src/tolk.ico");
    winresource::WindowsResource::new()
        .set_icon("../../src/tolk.ico")
        .set("ProductName", "Tolk")
        .set("FileDescription", "Tolk Pearl Setup")
        .compile()
        .unwrap();
}
