fn main() {
    // Read by option_env! in updates.rs.
    println!("cargo:rerun-if-env-changed=TRENDKNIP_UPDATE_URL");
    println!("cargo:rerun-if-env-changed=TRENDKNIP_UPDATE_PUBKEY");
    tauri_build::build()
}
