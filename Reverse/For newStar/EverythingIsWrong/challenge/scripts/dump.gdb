set pagination off
set confirm off
set breakpoint pending on
set print thread-events off
set use-coredump-filter on
handle SIGSEGV nostop noprint pass
handle SIGBUS nostop noprint pass
handle SIGILL nostop noprint pass
handle SIGFPE nostop noprint pass
handle SIGPIPE nostop noprint pass
handle SIGUSR1 nostop noprint pass
handle SIGUSR2 nostop noprint pass
break read if $rdi == 0
ignore 1 1
commands
  silent
python
import gdb
import os

pid = gdb.selected_inferior().pid
try:
    with open(f"/proc/{pid}/coredump_filter", "w") as handle:
        handle.write("0x3\n")
except OSError as exc:
    print(f"dump: could not set coredump_filter: {exc}")
gdb.execute("generate-core-file " + os.environ.get("VAULT_CORE_OUT", "/var/lib/vault/core.gdb"))
end
  kill
  quit
end
run
