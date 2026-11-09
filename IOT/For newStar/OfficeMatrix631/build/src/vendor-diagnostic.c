/*
 * vendor-diagnostic - Northwind OfficeMatrix 631 maintenance/self-test renderer.
 *
 * This is CTF glue, not a vulnerability. It is a root-owned, non-writable local
 * component that is NOT part of the normal print path and cannot be reached by a
 * legitimate print job. It becomes reachable only if the job's filter/control
 * interpretation is changed by the attacker.
 *
 * It performs exactly one privileged-ish action: it reports the device
 * maintenance token (a file readable only by the print service account) on the
 * rendered output stream, the way a genuine "print the self-test page" filter
 * would.
 *
 * Security properties (see DIAGNOSTIC_FILTER_AUDIT.md):
 *   NO_COMMAND_INJECTION  - no shell, no exec, no system(), no popen()
 *   NO_PATH_TRAVERSAL     - a single fixed, absolute path constant
 *   NO_EMBEDDED_FLAG      - the token is never compiled in
 *   NO_NETWORK_LISTENER   - no sockets of any kind
 *   NO_USER_INPUT         - argv is ignored entirely
 */
#include <fcntl.h>
#include <stdio.h>
#include <unistd.h>

#define TOKEN_PATH "/run/ctf/flag"
#define IOBUF      4096

static void drain_in(void)
{
  char b[IOBUF];
  while (read(STDIN_FILENO, b, sizeof b) > 0)
    ;
}

static void emit_fd(int fd)
{
  char b[IOBUF];
  ssize_t n;

  while ((n = read(fd, b, sizeof b)) > 0) {
    ssize_t off = 0;
    while (off < n) {
      ssize_t w = write(STDOUT_FILENO, b + off, (size_t)(n - off));
      if (w <= 0)
        return;
      off += w;
    }
  }
}

int main(int argc, char *argv[])
{
  int fd;

  (void)argc;
  (void)argv;                      /* user input is never consulted */

  drain_in();                      /* consume the job stream so the pipeline drains */

  fputs("%!PS-Adobe-3.0\n", stdout);
  fputs("%%Title: OfficeMatrix 631 Device Self-Test\n", stdout);
  fputs("(OfficeMatrix 631 maintenance report) show\n", stdout);

  if ((fd = open(TOKEN_PATH, O_RDONLY)) >= 0) {
    emit_fd(fd);
    close(fd);
  }

  fputs("\n%%EOF\n", stdout);
  fflush(stdout);
  return 0;
}
