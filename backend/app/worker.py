"""Resource-bounded Linux analysis subprocess with syscall restrictions."""
import ctypes
import errno
import json
import resource
import sys


def isolate() -> None:
    """Deny new network endpoints, process execution and io_uring in the worker."""
    lib = ctypes.CDLL("libseccomp.so.2")
    lib.seccomp_init.argtypes = [ctypes.c_uint32]
    lib.seccomp_init.restype = ctypes.c_void_p
    lib.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    lib.seccomp_rule_add.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_uint]
    lib.seccomp_load.argtypes = [ctypes.c_void_p]
    lib.seccomp_release.argtypes = [ctypes.c_void_p]
    context = lib.seccomp_init(0x7FFF0000)
    if not context:
        raise RuntimeError("seccomp_init")
    try:
        for name in (b"socket",b"socketpair",b"socketcall",b"connect",b"execve",b"execveat",
                     b"ptrace",b"io_uring_setup"):
            number = lib.seccomp_syscall_resolve_name(name)
            if number != -1 and lib.seccomp_rule_add(context,0x00050000 | errno.EPERM,number,0):
                raise RuntimeError("seccomp_rule_add")
        if lib.seccomp_load(context):
            raise RuntimeError("seccomp_load")
    finally:
        lib.seccomp_release(context)


if __name__ == "__main__":
    resource.setrlimit(resource.RLIMIT_CPU, (24, 25))
    ceiling = 1024 * 1024 * 1024
    resource.setrlimit(resource.RLIMIT_AS, (ceiling, ceiling))
    from .analysis import MAX_BYTES, analyze
    isolate()
    data = sys.stdin.buffer.read(MAX_BYTES + 1)
    if not 0 < len(data) <= MAX_BYTES:
        raise ValueError("Invalid sample size")
    json.dump(analyze(data, int(sys.argv[1]), int(sys.argv[2])), sys.stdout, allow_nan=False)
