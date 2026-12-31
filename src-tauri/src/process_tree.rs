//! Ties the backend and everything it starts to the lifetime of the app.
//!
//! The backend runs FFmpeg as a child process. Ending only the backend would
//! leave a render running, and on Windows that also keeps files locked, which
//! breaks the next update.

use std::process::{Child, Command};

#[cfg(unix)]
mod platform {
    use super::*;
    use std::os::unix::process::CommandExt;

    /// The backend leads its own process group, so one signal reaches them all.
    pub struct ProcessTree(libc::pid_t);

    pub fn prepare(command: &mut Command) {
        command.process_group(0);
    }

    impl ProcessTree {
        pub fn attach(child: &Child) -> std::io::Result<Self> {
            Ok(Self(child.id() as libc::pid_t))
        }

        pub fn kill(&self) {
            // SAFETY: plain system call without memory access. The group exists as
            // long as one member does; otherwise the call fails without effect.
            unsafe {
                libc::killpg(self.0, libc::SIGKILL);
            }
        }
    }
}

/// Based on `windows_job.rs` from zhouxiaoka/autoclip (MIT), see
/// THIRD_PARTY_NOTICES.md.
#[cfg(windows)]
mod platform {
    use super::*;
    use std::mem::{size_of, zeroed};
    use std::os::windows::{io::AsRawHandle, process::CommandExt};
    use windows_sys::Win32::Foundation::{CloseHandle, HANDLE};
    use windows_sys::Win32::System::JobObjects::{
        AssignProcessToJobObject, CreateJobObjectW, JobObjectExtendedLimitInformation,
        SetInformationJobObject, TerminateJobObject, JOBOBJECT_EXTENDED_LIMIT_INFORMATION,
        JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE,
    };
    use windows_sys::Win32::System::Threading::CREATE_NO_WINDOW;

    /// A job object. Windows ends all members when the last handle closes, so
    /// this also works when the app itself is killed.
    pub struct ProcessTree(HANDLE);

    // SAFETY: a kernel handle is not bound to the thread that created it.
    unsafe impl Send for ProcessTree {}

    pub fn prepare(command: &mut Command) {
        command.creation_flags(CREATE_NO_WINDOW);
    }

    impl ProcessTree {
        pub fn attach(child: &Child) -> std::io::Result<Self> {
            // SAFETY: the pointers refer to live local values of the size passed
            // along, and every handle is checked before use.
            unsafe {
                let handle = CreateJobObjectW(std::ptr::null(), std::ptr::null());
                if handle.is_null() {
                    return Err(std::io::Error::last_os_error());
                }
                let tree = Self(handle);
                let mut limits: JOBOBJECT_EXTENDED_LIMIT_INFORMATION = zeroed();
                limits.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
                let configured = SetInformationJobObject(
                    handle,
                    JobObjectExtendedLimitInformation,
                    std::ptr::addr_of!(limits).cast(),
                    size_of::<JOBOBJECT_EXTENDED_LIMIT_INFORMATION>() as u32,
                );
                if configured == 0 || AssignProcessToJobObject(handle, child.as_raw_handle()) == 0 {
                    return Err(std::io::Error::last_os_error());
                }
                Ok(tree)
            }
        }

        pub fn kill(&self) {
            // SAFETY: the handle is owned by self and still open.
            unsafe {
                TerminateJobObject(self.0, 1);
            }
        }
    }

    impl Drop for ProcessTree {
        fn drop(&mut self) {
            // SAFETY: the handle is owned by self and closed exactly once.
            unsafe {
                CloseHandle(self.0);
            }
        }
    }
}

pub use platform::{prepare, ProcessTree};
