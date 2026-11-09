#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include <stdlib.h>

void win(void) {
    system("/bin/sh");
}

int main(void) {
    char buf[0x40];

    setvbuf(stdin,  NULL, _IONBF, 0);
    setvbuf(stdout, NULL, _IONBF, 0);


    read(0, buf, 0x50);
   
    if (strncmp(buf + 0x38, "kale", 4)) 
    {
        puts("卡了？");
        exit(0);
    }
    


    if (strstr(buf, "kale") != NULL) 
    {
        puts("卡了");
        exit(0);
    }
    
    return 0;
}
