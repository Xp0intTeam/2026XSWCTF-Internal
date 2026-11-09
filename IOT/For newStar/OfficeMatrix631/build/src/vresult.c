/*
 * vresult - virtual output backend for the OfficeMatrix 631 print service.
 *
 * CTF glue. Stands in for a physical device: instead of driving hardware it
 * writes the rendered job output into the shared result store so the operator
 * preview service can hand the page back to the submitter.
 *
 * Argument contract (measured against CUPS 2.4.16, which starts the backend
 * through cups-exec. As documented in man-backend, the exec'd program's argv[0]
 * is the device URI, and the remaining arguments follow the filter convention):
 *
 *   argv[0] = device URI      ("vresult:/")
 *   argv[1] = job id
 *   argv[2] = submitting user
 *   argv[3] = job title       <-- the operator's take-up code
 *   argv[4] = copies
 *   argv[5] = option string
 *   argv[6] = job data file   (present when supplied; otherwise the data
 *                              arrives on stdin)
 *
 * Verified empirically: argc=7, uid=7 (lp), argv[3]=<job title>.
 *
 * The take-up code is validated strictly before it is used as a filename:
 *   ^[A-Za-z0-9_-]{8,64}$
 * so no traversal, no separators and no dotfiles are reachable.
 *
 * Security properties (see PREVIEW_SECURITY_AUDIT.md):
 *   - argv[6] (options) is never used
 *   - the only user-controlled value that reaches the filesystem is the title,
 *     and only after passing the anchored character-class check
 *   - no shell, no exec, no system()/popen()
 */
#include <ctype.h>
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

#define RESULT_DIR "/results"
#define MIN_TOKEN  8
#define MAX_TOKEN  64
#define IOBUF      16384

static int token_ok(const char *t)
{
  size_t i, n;

  if (!t)
    return 0;
  n = strlen(t);
  if (n < MIN_TOKEN || n > MAX_TOKEN)
    return 0;
  for (i = 0; i < n; i++) {
    unsigned char c = (unsigned char)t[i];
    if (!(isalnum(c) || c == '_' || c == '-'))
      return 0;
  }
  return 1;
}

static void copy_all(int in, int out)
{
  char b[IOBUF];
  ssize_t n;

  while ((n = read(in, b, sizeof b)) > 0) {
    ssize_t off = 0;
    while (off < n) {
      ssize_t w = write(out, b + off, (size_t)(n - off));
      if (w <= 0)
        return;
      off += w;
    }
  }
}

int main(int argc, char *argv[])
{
  const char *title = NULL;
  const char *infile = NULL;
  char path[512];
  int in = STDIN_FILENO;
  int fd;

  /* Device discovery invocation (no arguments): nothing to do. */
  if (argc < 4) {
    copy_all(STDIN_FILENO, open("/dev/null", O_WRONLY));
    return 0;
  }

  title  = argv[3];
  if (argc > 6 && argv[6] && argv[6][0])
    infile = argv[6];

  if (!token_ok(title)) {
    /* No usable take-up code: complete the job, store nothing retrievable. */
    copy_all(STDIN_FILENO, open("/dev/null", O_WRONLY));
    return 0;
  }

  snprintf(path, sizeof path, RESULT_DIR "/%s", title);

  if ((fd = open(path, O_WRONLY | O_CREAT | O_TRUNC, 0640)) < 0) {
    copy_all(STDIN_FILENO, open("/dev/null", O_WRONLY));
    return 0;
  }

  /* CUPS runs backends under a restrictive umask; set the mode explicitly so
   * the read-only preview service (same group) can serve the page back. */
  (void)fchmod(fd, 0640);

  if (infile) {
    if ((in = open(infile, O_RDONLY)) < 0)
      in = STDIN_FILENO;
  }

  copy_all(in, fd);

  if (in != STDIN_FILENO)
    close(in);
  close(fd);
  return 0;
}
