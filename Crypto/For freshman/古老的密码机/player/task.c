// 前辈的复古加密机
#include <stdio.h>

#define A 5
#define B 8   // 假密钥

int main() {
    FILE *fp = fopen("message.txt", "r");
    int ch;

    if (fp == NULL) {
        perror("message.txt");
        return 1;
    }
    while ((ch = fgetc(fp)) != EOF) {
        if (ch >= 'A' && ch <= 'Z')                   
            ch = 'A' + (A * (ch - 'A') + B) % 26;
        else if (ch >= 'a' && ch <= 'z')            
            ch = 'a' + (A * (ch - 'a') + B) % 26;
        putchar(ch);                                 
    }
    fclose(fp);
    return 0;
}

/* 某天机器吐出的一段密文：
 * Hqgd meyyqmmcd, az oce gdq dqghati vram tcvq, ko cbh kgyratq zatgbbo zqbb
 * atvc oced rgthm. A tqnqd vdemvqh kchqdt kgvrqkgvaym, mc A qtydolvqh
 * qnqdovrati wavr ko pqbcnqh gzzatq kgyratq pqzcdq A bqzv. Vrq sqo am ictq
 * wavr kq, pev rctqmvbo, av hcqm tcv kgvvqd keyr. Rqdq am ko bgmv kqmmgiq,
 * gth vrq mqydqv oce wgtv am rahhqt atmahq: FMWYVZ{ydolv0_am_34mo_gm_o0e_
 * st0w_je5v_s33l_i01ti} Az oce kgtgiqh vc dqgh vram zgd, oce gbdqgho cwt
 * vrq kgyratq. Vdqgv rqd wqbb, mrq ctbo rgm vrdqq rethdqh gth vwqbnq sqom
 * gtowgo. Zgdqwqbb, gth wqbyckq vc vrq ybep cz ybgmmaygb ydolvcidglro.
 */
