fn main() {
    println!("cargo:rerun-if-changed=../../src/tolk.ico");
    winresource::WindowsResource::new()
        .set_icon("../../src/tolk.ico")
        .set("ProductName", "Tolk")
        .set("FileDescription", "Tolk Windows Setup")
        .set("CompanyName", "Tolk Open Source Project")
        .set("OriginalFilename", "Tolk-Setup-x64.exe")
        .set("InternalName", "tolk_setup")
        .set("LegalCopyright", "Copyright (c) Tolk Contributors (AGPL-3.0)")
        .set_manifest(
            r#"<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<assembly xmlns="urn:schemas-microsoft-com:asm.v1" manifestVersion="1.0">
  <trustInfo xmlns="urn:schemas-microsoft-com:asm.v3">
    <security>
      <requestedPrivileges>
        <requestedExecutionLevel level="asInvoker" uiAccess="false"/>
      </requestedPrivileges>
    </security>
  </trustInfo>
  <compatibility xmlns="urn:schemas-microsoft-com:compatibility.v1">
    <application>
      <supportedOS Id="{8e0f7a12-bfb3-4fe8-b9a5-48fd50a15a9a}"/>
    </application>
  </compatibility>
</assembly>"#,
        )
        .compile()
        .unwrap();
}
