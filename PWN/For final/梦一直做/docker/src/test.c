/*gcc -O1 -fno-omit-frame-pointer -fPIE -pie -fstack-protector-all \
    -D_FORTIFY_SOURCE=2 -fcf-protection=none \
    -Wl,-z,relro,-z,now -Wl,-z,noexecstack \
    -o pwn test.c poprdi.s*/
#include<stdio.h>
#include <stdlib.h>
int dream_num;
int record_times=1;
void init(void)
{
    setbuf(stdin,0);
    setbuf(stdout,0);
    setbuf(stderr,0);

}
void menu(void)
{
    puts("1.Recall");
    puts("2.Record");
    puts("3.Sleep");
    puts("4.give up");

}
long my_read(void)
{
    char s[0xb8];
    memset(s,0,0xb8);
    read(0,s,0x70);
    return atoll(s);
} 
void Record(char *s)
{
    if(!record_times)
    {
        puts("The ink has run out.");
        return ;
    }
    record_times=0;
    int num2;
    long v1;
    puts("Which page do you want to record?");
    num2=my_read();
    if ((unsigned int)num2 > 14)
    {
        puts("This notebook has only 14 pages");
        return 0;
    }
    puts("content:");
    read(0, &s[num2*8-8], 8);
}
void sleep()
{
    puts("Dreaming");
    dream_num+=1;
}
int  Recall(char *s)
{
    int num2;
    char *v1;
    puts("Which day's dream do you want to recall?");
    num2=my_read();
    if ((num2 < dream_num-3)&&!s[num2*8-8])
    {
        puts("You can't remember clearly");
        return 0;
    }
    if ((unsigned int)num2 >dream_num)
    {
        puts("???");
        return 0;
    }
    v1=&s[num2*8-8];
    puts(v1);
    return 0;
}
void give_up(void)
{
    puts("You don't care about these dreams");
    exit(0);
}
int main(void)
{
    init();
    char s[0x80];
    int choice;
    memset(s,0,0x80);
    puts("You keep dreaming a lot lately, and you're trying to deal with it");
    while(1)
    {
        if(dream_num>14)
        {
            puts("You're used to it and don't care anymore");
            exit(0);
        }
        menu();
        puts("Your choice:");
        choice=my_read();
        switch(choice)
        {
            case 1:Recall(s);break;
            case 2:Record(s);break;
            case 3:sleep();break;
            case 4:give_up();break;
            default:puts("input error");
        }
    }
    return 0;

}
