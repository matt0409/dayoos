//! {{APP_NAME}} — basic Dayo application scaffold (Rust).
//! EXPERIMENTAL: rustc/cargo are not in the Dayo base image
//! yet (`dayo doctor` reports cargo as missing). This
//! template exists so the project shape is ready when a
//! Rust toolchain lands; it is not built by the SDK today.

fn main() {
    println!("Hello from {{APP_NAME}}!");
}
