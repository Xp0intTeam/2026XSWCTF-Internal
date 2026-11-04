#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

static void read_line(char *dst, int max)
{
    int i = 0;
    char c;
    while (i + 1 < max && read(0, &c, 1) == 1 && c != '\n')
        dst[i++] = c;
    dst[i] = '\0';
}

void vuln(void)
{
    char buf[64];
    long slot[2];
    register signed long idx;
    register unsigned long long val;

    slot[0] = 0;
    slot[1] = 0;

    while (1) {
        printf("1.write 2.log 3.leave\n> ");
        read_line(buf, 64);
        if (buf[0] == '1') {                    // 写槽位
            printf("idx: ");
            read_line(buf, 64);
            idx = strtol(buf, NULL, 10);
            printf("val: ");
            read_line(buf, 64);
            val = strtoull(buf, NULL, 10);
            if (idx < 0 || idx > 13) {          // 13 恰好够写完 ROP
                printf("no\n");
                continue;
            }
            slot[idx] = (long)val;
            printf("ok\n");
        } else if (buf[0] == '2') {             // 记日志
            printf("log: ");
            read(0, buf, 64);
            if (memchr(buf, 'n', 64) || memchr(buf, 'N', 64)) {
                printf("no\n");                 // 过滤 %n，只允许泄露
                continue;
            }
            printf(buf);                        // 格式化字符串
            printf("\n");
        } else if (buf[0] == '3') {
            printf("bye\n");
            return;
        }
    }
}

int main(void)
{
    asm volatile("" ::: "x19", "x20");          // 让 main 保存 x19/x20，供 ret2libc 用
    setvbuf(stdout, NULL, _IONBF, 0);
    vuln();
    return 0;
}
