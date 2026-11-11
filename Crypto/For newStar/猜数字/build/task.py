import random

c = 1
r = 1
while r:
    print()
    print('欢迎来到我的猜数游戏！')
    print('我心里想一个 0~4300000000 的数，你来猜是多少，我会告诉你大了还是小了，猜对了就能获得 flag ！')
    print(f'你有 {c} 次机会')
    b = random.getrandbits(32)
    for i in range(c):
        a = input(f'第{i+1}次，你觉得数字是：')
        if not a.isdecimal():
            print("再见~")
            r = 0
            break
        a = int(a)
        if a > b:
            print('大了')
        elif a < b:
            print('小了')
        else:
            print('猜对啦！')
            print(open('flag').read())
            r = 0
            break
    else:
        print(f'你输了！答案是：{b}，再接再厉！')
