/*
 * GhostWorker -- loader shim.
 *
 * 用途：把 worker 可执行体搬进匿名内存文件（memfd）里执行，并删掉磁盘上的
 * 原始 ELF，做到“运行中但磁盘上不存在”。
 *
 * 用法：
 *   launcher <engine.bin> <target.cfg> <target.enc> <target-name> \
 *            <practice.cfg> <practice.enc> <practice-name>
 *
 * 顺序：读入 ELF -> 建两个 memfd 并写入内容 -> unlink 原始 ELF ->
 *       fork 两个子进程分别 fexecve 同一份内存镜像（目标进程 / 演练对照进程）
 *       -> 自己退出（子进程被 init 收养）。
 */
#define _GNU_SOURCE

#include <errno.h>
#include <fcntl.h>
#include <stddef.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <unistd.h>

extern char **environ;

static int gw_write_all(int fd, const void *data, size_t len)
{
    const unsigned char *cursor = (const unsigned char *)data;

    while (len > 0) {
        ssize_t wrote = write(fd, cursor, len);

        if (wrote > 0) {
            cursor += wrote;
            len -= (size_t)wrote;
            continue;
        }
        if (wrote < 0 && errno == EINTR)
            continue;
        return -1;
    }
    return 0;
}

static unsigned char *gw_read_file(const char *path, size_t *len_out)
{
    unsigned char *buffer = NULL;
    size_t capacity = 0;
    size_t used = 0;
    int fd;

    fd = open(path, O_RDONLY);
    if (fd < 0)
        return NULL;

    for (;;) {
        ssize_t got;

        if (used == capacity) {
            unsigned char *grown;
            size_t next = (capacity == 0) ? 65536 : capacity * 2;

            grown = (unsigned char *)realloc(buffer, next);
            if (grown == NULL) {
                free(buffer);
                close(fd);
                return NULL;
            }
            buffer = grown;
            capacity = next;
        }
        got = read(fd, buffer + used, capacity - used);
        if (got > 0) {
            used += (size_t)got;
            continue;
        }
        if (got == 0)
            break;
        if (errno == EINTR)
            continue;
        free(buffer);
        close(fd);
        return NULL;
    }
    close(fd);

    if (used == 0) {
        free(buffer);
        return NULL;
    }
    *len_out = used;
    return buffer;
}

static int gw_memfd_image(const unsigned char *image, size_t len, const char *tag)
{
    int fd;

    fd = memfd_create(tag, MFD_CLOEXEC);
    if (fd < 0)
        return -1;
    if (gw_write_all(fd, image, len) != 0) {
        close(fd);
        return -1;
    }
    return fd;
}

static void gw_child_exec(int fd, char *const child_argv[])
{
    static const char failed[] = "launcher: fexecve failed\n";

    fexecve(fd, child_argv, environ);
    (void)!write(STDERR_FILENO, failed, sizeof(failed) - 1);
    _exit(127);
}

/* memfd 名字只区分 a/b，不带 target/practice 语义 */
static const char *gw_engine_tag(const char *role)
{
    return (role != NULL && role[0] == 'b') ? "gw-engine-b" : "gw-engine-a";
}

int main(int argc, char **argv)
{
    static const char usage[] =
        "usage: launcher <engine.bin> <cfg-a> <enc-a> <role-a> "
        "<cfg-b> <enc-b> <role-b>\n";
    unsigned char *image;
    size_t image_len = 0;
    char *target_argv[5];
    char *practice_argv[5];
    int target_fd;
    int practice_fd;

    if (argc != 8) {
        (void)!write(STDERR_FILENO, usage, sizeof(usage) - 1);
        return 2;
    }

    image = gw_read_file(argv[1], &image_len);
    if (image == NULL)
        return 3;

    target_fd = gw_memfd_image(image, image_len, gw_engine_tag(argv[4]));
    practice_fd = gw_memfd_image(image, image_len, gw_engine_tag(argv[7]));
    if (target_fd < 0 || practice_fd < 0)
        return 4;

    /* 内存镜像已经就位，磁盘上的副本可以消失了 */
    memset(image, 0, image_len);
    free(image);
    (void)unlink(argv[1]);

    /* argv[0] 用原始 ELF 路径（足够长），worker 会把它覆写成伪装进程名 */
    target_argv[0] = argv[1];
    target_argv[1] = argv[2];
    target_argv[2] = argv[3];
    target_argv[3] = argv[4];
    target_argv[4] = NULL;

    practice_argv[0] = argv[1];
    practice_argv[1] = argv[5];
    practice_argv[2] = argv[6];
    practice_argv[3] = argv[7];
    practice_argv[4] = NULL;

    if (fork() == 0)
        gw_child_exec(target_fd, target_argv);
    if (fork() == 0)
        gw_child_exec(practice_fd, practice_argv);

    close(target_fd);
    close(practice_fd);
    return 0;
}
