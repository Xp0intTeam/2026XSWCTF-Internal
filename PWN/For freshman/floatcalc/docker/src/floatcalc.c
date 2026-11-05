#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

int n;

void win(void)
{
    system("/bin/sh");
}

int checkDecimalPlaces(float f)
{
    char tmp[64];
    char *dot;

    snprintf(tmp, sizeof(tmp), "%g", (double)f);
    dot = strchr(tmp, '.');
    if (dot == NULL)
        return 1;
    return strlen(dot + 1) <= 1;
}

void backdoor(void)
{
    char buf[0x400] = {0};

    if (n != 0)
    {
        puts("Create note");
        printf("> ");
        read(0, buf, n);
    }
}

int main(void)
{
    float a, b;

    setvbuf(stdout, NULL, 2, 0); /* _IONBF */
    setvbuf(stdin, NULL, 2, 0);

    puts("Floater Calculator");
    printf("> ");
    scanf("%f", &a);
    printf("> ");
    scanf("%f", &b);

    if (a < 0.0f || b < 0.0f || a > 10.0f || b > 10.0f)
    {
        puts("No Hack");
        exit(1);
    }

    /* 漏洞核心:只检查 a 的小数位,b 不检查 => b 可以取 0.001 */
    if (!checkDecimalPlaces(a))
    {
        a = 1.0f;
        b = 1.0f;
    }

    n = (int)(a / b);

    backdoor();
    return 0;
}
