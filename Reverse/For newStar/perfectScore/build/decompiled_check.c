
/* WARNING: Type propagation algorithm not settling */
/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

void FUN_001c3a10(long param_1,ulong param_2)

{
  undefined4 uVar1;
  undefined4 uVar2;
  undefined4 uVar3;
  int iVar4;
  int iVar5;
  ulong uVar6;
  undefined8 uVar7;
  undefined8 uVar8;
  long *******ppppppplVar9;
  long *******ppppppplVar10;
  long ******pppppplVar11;
  long *******ppppppplVar12;
  long *******ppppppplVar13;
  undefined8 *puVar14;
  byte bVar15;
  long ******pppppplVar16;
  long lVar17;
  long *****ppppplVar18;
  long *******ppppppplVar19;
  long ******pppppplVar20;
  long *******ppppppplVar21;
  long *******ppppppplVar22;
  long ******pppppplVar23;
  long ******pppppplVar24;
  int iVar25;
  long ******pppppplVar26;
  long *******ppppppplStack_138;
  long *******ppppppplStack_130;
  long *******ppppppplStack_128;
  long *******ppppppplStack_120;
  long *******ppppppplStack_118;
  undefined8 uStack_110;
  undefined8 uStack_108;
  undefined8 uStack_100;
  byte bStack_f8;
  byte bStack_f7;
  byte bStack_f6;
  byte bStack_f5;
  byte bStack_f4;
  byte bStack_f3;
  byte bStack_f2;
  byte bStack_f1;
  byte bStack_f0;
  byte bStack_ef;
  byte bStack_ee;
  byte bStack_ed;
  byte bStack_ec;
  byte bStack_eb;
  byte bStack_ea;
  byte bStack_e9;
  undefined8 uStack_e0;
  undefined8 uStack_d8;
  long *******ppppppplStack_d0;
  long *******ppppppplStack_c8;
  long *******appppppplStack_c0 [5];
  long lStack_98;
  long *******ppppppplStack_90;
  long *******ppppppplStack_88;
  long *******appppppplStack_80 [2];
  long ******pppppplStack_70;
  undefined4 uStack_64;
  undefined8 uStack_60;
  undefined8 uStack_58;
  long lStack_38;
  
  param_2 = param_2 & 0xffffffff;
  iVar4 = *(int *)(param_1 + 4);
  lStack_98 = param_1;
  FUN_001cd530(*(undefined8 *)(&DAT_00a079a0 + param_2 * 0x18),
               *(undefined8 *)(&DAT_00a079a8 + param_2 * 0x18));
  if (iVar4 <= **(int **)(&DAT_00a079a0 + param_2 * 0x18)) {
    uStack_d8 = (long *******)0x3b;
    ppppppplStack_138 = (long *******)&ppppppplStack_128;
    ppppppplStack_138 = (long *******)FUN_006acdb0(&ppppppplStack_138,&uStack_d8,0);
    uVar7 = _UNK_007e51d5;
    ppppppplStack_128 = uStack_d8;
    *(ulong *)((long)ppppppplStack_138 + 0x2b) = CONCAT35(_UNK_007e51d2,_DAT_007e51cd);
    *(undefined8 *)((long)ppppppplStack_138 + 0x33) = uVar7;
    pppppplVar26 = (long ******)CONCAT53(_DAT_007e51cd,_UNK_007e51ca);
    ppppppplStack_138[4] = _DAT_007e51c2;
    ppppppplStack_138[5] = pppppplVar26;
    pppppplVar26 = _UNK_007e51ba;
    ppppppplStack_138[2] = _DAT_007e51b2;
    ppppppplStack_138[3] = pppppplVar26;
    uVar3 = _UNK_007e51ae;
    uVar2 = _UNK_007e51aa;
    uVar1 = _UNK_007e51a6;
    *(undefined4 *)ppppppplStack_138 = _DAT_007e51a2;
    *(undefined4 *)((long)ppppppplStack_138 + 4) = uVar1;
    *(undefined4 *)(ppppppplStack_138 + 1) = uVar2;
    *(undefined4 *)((long)ppppppplStack_138 + 0xc) = uVar3;
    *(undefined1 *)((long)ppppppplStack_138 + (long)uStack_d8) = 0;
    ppppppplStack_130 = uStack_d8;
    FUN_001bedf0(lStack_98,&ppppppplStack_138);
    ppppppplVar9 = ppppppplStack_138;
    ppppppplVar10 = ppppppplStack_128;
    if ((long ********)ppppppplStack_138 == &ppppppplStack_128) {
      return;
    }
    goto LAB_001c488b;
  }
  ppppppplStack_138 = (long *******)0x3f;
  uStack_d8 = (long *******)&ppppppplStack_c8;
  uStack_d8 = (long *******)FUN_006acdb0(&uStack_d8,&ppppppplStack_138,0);
  uVar7 = _UNK_007e5176;
  ppppppplStack_c8 = ppppppplStack_138;
  *(ulong *)((long)uStack_d8 + 0x2f) = CONCAT71(_UNK_007e516f,DAT_007e516e);
  *(undefined8 *)((long)uStack_d8 + 0x37) = uVar7;
  pppppplVar26 = (long ******)CONCAT17(DAT_007e516e,_UNK_007e5167);
  uStack_d8[4] = _DAT_007e515f;
  uStack_d8[5] = pppppplVar26;
  pppppplVar26 = _UNK_007e5157;
  uStack_d8[2] = _DAT_007e514f;
  uStack_d8[3] = pppppplVar26;
  uVar3 = _UNK_007e514b;
  uVar2 = _UNK_007e5147;
  uVar1 = _UNK_007e5143;
  *(undefined4 *)uStack_d8 = _DAT_007e513f;
  *(undefined4 *)((long)uStack_d8 + 4) = uVar1;
  *(undefined4 *)(uStack_d8 + 1) = uVar2;
  *(undefined4 *)((long)uStack_d8 + 0xc) = uVar3;
  *(undefined1 *)((long)uStack_d8 + (long)ppppppplStack_138) = 0;
  ppppppplStack_d0 = ppppppplStack_138;
  FUN_001bef70(lStack_98);
  uVar6 = FUN_001bdb90(&uStack_d8);
  iVar4 = FUN_001dcfc0(_DAT_00a07e50);
  iVar5 = FUN_001dcfa0(_DAT_00a07e50);
  iVar25 = (int)(uVar6 >> 0x20);
  iVar5 = iVar5 - (int)uVar6;
  uVar7 = FUN_001e2af0(iVar25 + 5,(int)uVar6 + 2,
                       (((iVar4 - iVar25) - ((iVar4 - iVar25) + -5 >> 0x1f)) + -5 >> 1) + -1,
                       ((iVar5 - (iVar5 + -2 >> 0x1f)) + -2 >> 1) + -1);
  uVar8 = FUN_001e2b10(uVar7,iVar25 + 3,uVar6 & 0xffffffff,1,1);
  FUN_001dbdd0(uVar7,0,0);
  FUN_001e35b0(uVar7);
  FUN_001dcdf0(uVar8,0x1400);
  FUN_001e3070(uVar8,0,0,uStack_d8);
  FUN_001dbdd0(uVar7,0,0);
  FUN_001e35b0(uVar7);
  FUN_001e35b0(uVar8);
  FUN_00237430(_DAT_00a07e50,1);
  do {
    iVar4 = FUN_001de050(_DAT_00a07e50);
  } while (iVar4 != -1);
  FUN_00237430(_DAT_00a07e50,0);
  FUN_001dba60();
  FUN_00237680(1);
  uStack_e0 = (long *******)(&DAT_00a079a0 + param_2 * 0x18);
  iVar4 = FUN_001e0120(uVar8,iVar25 + 1,1);
  if (iVar4 != -1) {
    FUN_001de160(uVar8,&ppppppplStack_138,0x32);
  }
  FUN_00237680(0);
  FUN_001dbab0();
  ppppppplVar10 = (long *******)appppppplStack_80;
  ppppppplStack_90 = ppppppplVar10;
  ppppppplVar9 = (long *******)thunk_FUN_00730a50(&ppppppplStack_138);
  uStack_58 = ppppppplVar9;
  if ((long *******)0xf < ppppppplVar9) {
    ppppppplVar10 = (long *******)FUN_006acdb0(&ppppppplStack_90,&uStack_58,0);
    appppppplStack_80[0] = uStack_58;
    ppppppplStack_90 = ppppppplVar10;
  }
  if (ppppppplVar9 != (long *******)0x0) {
    if (ppppppplVar9 == (long *******)0x1) {
      *(undefined1 *)ppppppplVar10 = ppppppplStack_138._0_1_;
    }
    else {
      thunk_FUN_0072f290(ppppppplVar10,&ppppppplStack_138,ppppppplVar9);
    }
  }
  *(undefined1 *)((long)ppppppplStack_90 + (long)uStack_58) = 0;
  ppppppplStack_88 = uStack_58;
  FUN_001db970(uVar8);
  FUN_001db970(uVar7);
  if ((long ********)uStack_d8 != &ppppppplStack_c8) {
    thunk_FUN_0072db30(uStack_d8,(undefined1 *)((long)ppppppplStack_c8 + 1));
  }
  ppppppplVar9 = uStack_e0;
  iVar4 = *(int *)(lStack_98 + 4);
  FUN_001cd530(*uStack_e0,uStack_e0[1]);
  ppppppplVar13 = ppppppplStack_90;
  ppppppplVar10 = uStack_e0;
  if (*(int *)*ppppppplVar9 < iVar4) {
    uStack_d8 = (long *******)CONCAT44(uStack_d8._4_4_,iVar4);
    ppppppplStack_d0 = (long *******)appppppplStack_c0;
    ppppppplStack_138 = ppppppplStack_88;
    if ((long *******)0xf < ppppppplStack_88) {
      ppppppplStack_d0 = (long *******)FUN_006acdb0(&ppppppplStack_d0,&ppppppplStack_138,0);
      appppppplStack_c0[0] = ppppppplStack_138;
    }
    if (ppppppplStack_138 != (long *******)0xffffffffffffffff) {
      if (ppppppplStack_138 == (long *******)0x0) {
        *(undefined1 *)ppppppplStack_d0 = *(undefined1 *)ppppppplVar13;
      }
      else {
        thunk_FUN_0072f290(ppppppplStack_d0,ppppppplVar13,
                           (undefined1 *)((long)ppppppplStack_138 + 1));
      }
    }
    ppppppplVar22 = ppppppplStack_d0;
    ppppppplVar12 = ppppppplStack_138;
    ppppppplStack_c8 = ppppppplStack_138;
    ppppppplVar9 = (long *******)*ppppppplVar10;
    ppppppplVar13 = (long *******)ppppppplVar10[1];
    if (ppppppplVar13 == (long *******)ppppppplVar10[2]) {
      if ((long)ppppppplVar13 - (long)ppppppplVar9 == 0x7ffffffffffffff8) {
                    /* WARNING: Subroutine does not return */
        FUN_001ba660(&UNK_007e5640);
      }
      uVar6 = (ulong)((long)ppppppplVar13 - (long)ppppppplVar9) >> 3;
      uVar6 = uVar6 * -0x6666666666666666 + (ulong)(uVar6 * -0x3333333333333333 == 0);
      if (0x333333333333332 < uVar6) {
        uVar6 = 0x333333333333333;
      }
      lStack_38 = uVar6 * 0x28;
      pppppplStack_70 = (long ******)FUN_0062dfc0();
      *(undefined4 *)pppppplStack_70 = (undefined4)uStack_d8;
      pppppplVar26 = pppppplStack_70 + 3;
      pppppplStack_70[1] = (long *****)pppppplVar26;
      uStack_60 = ppppppplStack_d0;
      pppppplVar11 = pppppplVar26;
      ppppppplStack_138 = ppppppplVar12;
      if ((long *******)0xf < ppppppplVar12) {
        pppppplVar16 = pppppplStack_70 + 1;
        pppppplVar11 = (long ******)FUN_006acdb0(pppppplVar16,&ppppppplStack_138,0);
        *pppppplVar16 = (long *****)pppppplVar11;
        *pppppplVar26 = (long *****)ppppppplStack_138;
      }
      if (ppppppplStack_138 != (long *******)0xffffffffffffffff) {
        if (ppppppplStack_138 == (long *******)0x0) {
          *(undefined1 *)pppppplVar11 = *(undefined1 *)uStack_60;
        }
        else {
          thunk_FUN_0072f290(pppppplVar11,uStack_60,(undefined1 *)((long)ppppppplStack_138 + 1));
        }
      }
      pppppplStack_70[2] = (long *****)ppppppplStack_138;
      if (ppppppplVar9 == ppppppplVar13) {
        pppppplVar26 = pppppplStack_70 + 5;
        pppppplVar11 = pppppplStack_70;
      }
      else {
        pppppplVar11 = pppppplStack_70 + 8;
        ppppppplVar10 = ppppppplVar9 + 3;
        do {
          pppppplVar26 = pppppplVar11;
          *(undefined4 *)(pppppplVar26 + -3) = *(undefined4 *)(ppppppplVar10 + -3);
          pppppplVar26[-2] = (long *****)pppppplVar26;
          if (ppppppplVar10 == (long *******)ppppppplVar10[-2]) {
            pppppplVar11 = ppppppplVar10[-1];
            thunk_FUN_0072f290(pppppplVar26,ppppppplVar10,(long)pppppplVar11 + 1);
          }
          else {
            pppppplVar26[-2] = (long *****)ppppppplVar10[-2];
            *pppppplVar26 = (long *****)*ppppppplVar10;
            pppppplVar11 = ppppppplVar10[-1];
          }
          pppppplVar26[-1] = (long *****)pppppplVar11;
          ppppppplVar10[-2] = (long ******)ppppppplVar10;
          *(undefined1 *)ppppppplVar10 = 0;
          ppppppplVar10[-1] = (long ******)0x0;
          ppppppplVar12 = ppppppplVar10 + 2;
          pppppplVar11 = pppppplVar26 + 5;
          ppppppplVar10 = ppppppplVar10 + 5;
        } while (ppppppplVar12 != ppppppplVar13);
        pppppplVar26 = pppppplVar26 + 2;
        ppppppplVar10 = uStack_e0;
        pppppplVar11 = pppppplStack_70;
      }
      pppppplStack_70 = pppppplVar11;
      if (ppppppplVar9 != (long *******)0x0) {
        thunk_FUN_0072db30(ppppppplVar9,(long)ppppppplVar10[2] - (long)ppppppplVar9);
      }
      *ppppppplVar10 = pppppplVar11;
      ppppppplVar10[1] = pppppplVar26;
      ppppppplVar10[2] = pppppplVar11 + uVar6 * 5;
    }
    else if (ppppppplVar9 == ppppppplVar13) {
      *(undefined4 *)ppppppplVar13 = (undefined4)uStack_d8;
      ppppppplVar9 = ppppppplVar13 + 3;
      ppppppplVar13[1] = (long ******)ppppppplVar9;
      ppppppplVar12 = ppppppplVar9;
      if ((long *******)0xf < ppppppplStack_138) {
        ppppppplVar12 = (long *******)FUN_006acdb0(ppppppplVar13 + 1,&ppppppplStack_138,0);
        ppppppplVar13[1] = (long ******)ppppppplVar12;
        *ppppppplVar9 = (long ******)ppppppplStack_138;
      }
      if (ppppppplStack_138 != (long *******)0xffffffffffffffff) {
        if (ppppppplStack_138 == (long *******)0x0) {
          *(undefined1 *)ppppppplVar12 = *(undefined1 *)ppppppplVar22;
        }
        else {
          thunk_FUN_0072f290(ppppppplVar12,ppppppplVar22,(undefined1 *)((long)ppppppplStack_138 + 1)
                            );
        }
      }
      ppppppplVar13[2] = (long ******)ppppppplStack_138;
      pppppplVar26 = ppppppplVar10[1] + 5;
      ppppppplVar10[1] = pppppplVar26;
    }
    else {
      ppppppplStack_138 = ppppppplVar10;
      ppppppplStack_130 = (long *******)CONCAT44(ppppppplStack_130._4_4_,(undefined4)uStack_d8);
      uStack_58 = ppppppplVar12;
      ppppppplStack_128 = (long *******)&ppppppplStack_118;
      if ((long *******)0xf < ppppppplVar12) {
        ppppppplStack_128 = (long *******)FUN_006acdb0(&ppppppplStack_128,&uStack_58,0);
        ppppppplStack_118 = uStack_58;
      }
      if (uStack_58 != (long *******)0xffffffffffffffff) {
        if (uStack_58 == (long *******)0x0) {
          *(undefined1 *)ppppppplStack_128 = *(undefined1 *)ppppppplVar22;
        }
        else {
          thunk_FUN_0072f290(ppppppplStack_128,ppppppplVar22,(undefined1 *)((long)uStack_58 + 1));
        }
      }
      ppppppplStack_120 = uStack_58;
      pppppplVar11 = uStack_e0[1];
      *(undefined4 *)pppppplVar11 = *(undefined4 *)(pppppplVar11 + -5);
      pppppplVar11[1] = (long *****)(pppppplVar11 + 3);
      pppppplVar26 = pppppplVar11 + -2;
      if ((long ******)pppppplVar11[-4] == pppppplVar26) {
        ppppplVar18 = pppppplVar11[-3];
        thunk_FUN_0072f290(pppppplVar11 + 3,pppppplVar26,(long)ppppplVar18 + 1);
      }
      else {
        pppppplVar11[1] = pppppplVar11[-4];
        ppppplVar18 = pppppplVar11[-3];
        pppppplVar11[3] = pppppplVar11[-2];
      }
      pppppplVar11[2] = ppppplVar18;
      pppppplVar11[-4] = (long *****)pppppplVar26;
      *(undefined1 *)(pppppplVar11 + -2) = 0;
      pppppplVar11[-3] = (long *****)0x0;
      ppppppplVar13 = (long *******)uStack_e0[1];
      uStack_e0[1] = (long ******)(ppppppplVar13 + 5);
      ppppppplVar10 = uStack_e0;
      while (ppppppplVar12 = ppppppplVar13 + -5, uStack_e0 = ppppppplVar10,
            ppppppplVar9 != ppppppplVar12) {
        *(undefined4 *)ppppppplVar12 = *(undefined4 *)(ppppppplVar13 + -10);
        ppppppplVar22 = (long *******)ppppppplVar13[-4];
        ppppppplVar10 = ppppppplVar13 + -2;
        if (ppppppplVar10 == ppppppplVar22) {
          ppppppplVar19 = (long *******)ppppppplVar13[-9];
          if (ppppppplVar13 + -7 == ppppppplVar19) goto LAB_001c4130;
          ppppppplVar22 = (long *******)0x0;
LAB_001c410f:
          ppppppplVar21 = ppppppplVar13 + -7;
          ppppppplVar13[-4] = (long ******)ppppppplVar19;
          *(undefined4 *)(ppppppplVar13 + -3) = *(undefined4 *)(ppppppplVar13 + -8);
          *(undefined4 *)((long)ppppppplVar13 + -0x14) =
               *(undefined4 *)((long)ppppppplVar13 + -0x3c);
          *(undefined4 *)(ppppppplVar13 + -2) = *(undefined4 *)(ppppppplVar13 + -7);
          *(undefined4 *)((long)ppppppplVar13 + -0xc) = *(undefined4 *)((long)ppppppplVar13 + -0x34)
          ;
          if (ppppppplVar22 == (long *******)0x0) {
            ppppppplVar13[-9] = (long ******)ppppppplVar21;
          }
          else {
            ppppppplVar13[-9] = (long ******)ppppppplVar22;
            ppppppplVar13[-7] = (long ******)ppppppplVar10;
            ppppppplVar21 = ppppppplVar22;
          }
        }
        else {
          ppppppplVar19 = (long *******)ppppppplVar13[-9];
          if (ppppppplVar13 + -7 != ppppppplVar19) {
            ppppppplVar10 = (long *******)*ppppppplVar10;
            goto LAB_001c410f;
          }
LAB_001c4130:
          if (ppppppplVar13[-8] != (long ******)0x0) {
            if (ppppppplVar13[-8] == (long ******)0x1) {
              *(undefined1 *)ppppppplVar22 = *(undefined1 *)ppppppplVar19;
            }
            else {
              thunk_FUN_0072f290();
            }
          }
          pppppplVar26 = ppppppplVar13[-8];
          *(undefined1 *)((long)ppppppplVar13[-4] + (long)pppppplVar26) = 0;
          ppppppplVar13[-3] = pppppplVar26;
          ppppppplVar21 = (long *******)ppppppplVar13[-9];
        }
        *(undefined1 *)ppppppplVar21 = 0;
        ppppppplVar13[-8] = (long ******)0x0;
        ppppppplVar10 = uStack_e0;
        ppppppplVar13 = ppppppplVar12;
      }
      *(undefined4 *)ppppppplVar9 = ppppppplStack_130._0_4_;
      ppppppplVar12 = (long *******)ppppppplVar9[1];
      ppppppplVar13 = ppppppplVar9 + 3;
      if (ppppppplVar12 == ppppppplVar13) {
        if ((long ********)ppppppplStack_128 == &ppppppplStack_118) goto LAB_001c41ab;
        ppppppplVar12 = (long *******)0x0;
LAB_001c417d:
        ppppppplVar9[1] = (long ******)ppppppplStack_128;
        ppppppplVar9[2] = (long ******)ppppppplStack_120;
        ppppppplVar9[3] = (long ******)ppppppplStack_118;
        ppppppplStack_128 = (long *******)&ppppppplStack_118;
        if (ppppppplVar12 != (long *******)0x0) {
          ppppppplStack_128 = ppppppplVar12;
          ppppppplStack_118 = ppppppplVar13;
        }
      }
      else {
        if ((long ********)ppppppplStack_128 != &ppppppplStack_118) {
          ppppppplVar13 = (long *******)*ppppppplVar13;
          goto LAB_001c417d;
        }
LAB_001c41ab:
        if (&ppppppplStack_130 != (long ********)ppppppplVar9) {
          if (ppppppplStack_120 != (long *******)0x0) {
            if (ppppppplStack_120 == (long *******)0x1) {
              *(undefined1 *)ppppppplVar12 = *(undefined1 *)ppppppplStack_128;
            }
            else {
              thunk_FUN_0072f290();
            }
          }
          *(undefined1 *)((long)ppppppplVar9[1] + (long)ppppppplStack_120) = 0;
          ppppppplVar9[2] = (long ******)ppppppplStack_120;
        }
      }
      *(undefined1 *)ppppppplStack_128 = 0;
      ppppppplStack_120 = (long *******)0x0;
      if ((long ********)ppppppplStack_128 != &ppppppplStack_118) {
        thunk_FUN_0072db30(ppppppplStack_128,(undefined1 *)((long)ppppppplStack_118 + 1));
      }
      pppppplVar26 = ppppppplVar10[1];
    }
    FUN_001cd530(*ppppppplVar10,pppppplVar26);
    pppppplVar26 = ppppppplVar10[1];
    pppppplVar11 = *ppppppplVar10 + 5;
    if (pppppplVar11 != pppppplVar26) {
      do {
        *(undefined4 *)(pppppplVar11 + -5) = *(undefined4 *)pppppplVar11;
        pppppplVar24 = (long ******)pppppplVar11[-4];
        pppppplVar16 = pppppplVar11 + -2;
        if (pppppplVar16 == pppppplVar24) {
          pppppplVar20 = (long ******)pppppplVar11[1];
          if (pppppplVar11 + 3 == pppppplVar20) goto LAB_001c4400;
          pppppplVar24 = (long ******)0x0;
LAB_001c43df:
          pppppplVar23 = pppppplVar11 + 3;
          pppppplVar11[-4] = (long *****)pppppplVar20;
          *(undefined4 *)(pppppplVar11 + -3) = *(undefined4 *)(pppppplVar11 + 2);
          *(undefined4 *)((long)pppppplVar11 + -0x14) = *(undefined4 *)((long)pppppplVar11 + 0x14);
          *(undefined4 *)(pppppplVar11 + -2) = *(undefined4 *)(pppppplVar11 + 3);
          *(undefined4 *)((long)pppppplVar11 + -0xc) = *(undefined4 *)((long)pppppplVar11 + 0x1c);
          if (pppppplVar24 == (long ******)0x0) {
            pppppplVar11[1] = (long *****)pppppplVar23;
          }
          else {
            pppppplVar11[1] = (long *****)pppppplVar24;
            pppppplVar11[3] = (long *****)pppppplVar16;
            pppppplVar23 = pppppplVar24;
          }
        }
        else {
          pppppplVar20 = (long ******)pppppplVar11[1];
          if (pppppplVar11 + 3 != pppppplVar20) {
            pppppplVar16 = (long ******)*pppppplVar16;
            goto LAB_001c43df;
          }
LAB_001c4400:
          if (pppppplVar11[2] != (long *****)0x0) {
            if (pppppplVar11[2] == (long *****)0x1) {
              *(undefined1 *)pppppplVar24 = *(undefined1 *)pppppplVar20;
            }
            else {
              thunk_FUN_0072f290();
            }
          }
          ppppplVar18 = pppppplVar11[2];
          *(undefined1 *)((long)pppppplVar11[-4] + (long)ppppplVar18) = 0;
          pppppplVar11[-3] = ppppplVar18;
          pppppplVar23 = (long ******)pppppplVar11[1];
        }
        *(undefined1 *)pppppplVar23 = 0;
        pppppplVar11[2] = (long *****)0x0;
        pppppplVar11 = pppppplVar11 + 5;
      } while (pppppplVar11 != pppppplVar26);
      pppppplVar26 = ppppppplVar10[1];
    }
    ppppppplVar10[1] = pppppplVar26 + -5;
    if ((long ******)pppppplVar26[-4] != pppppplVar26 + -2) {
      thunk_FUN_0072db30(pppppplVar26[-4],(long)pppppplVar26[-2] + 1);
    }
    if ((long ********)ppppppplStack_d0 != appppppplStack_c0) {
      thunk_FUN_0072db30(ppppppplStack_d0,(undefined1 *)((long)appppppplStack_c0[0] + 1));
    }
  }
  if (*(int *)(lStack_98 + 4) == 5000) {
    bVar15 = 0x88;
    lVar17 = 1;
    do {
      *(byte *)((long)&uStack_60 + lVar17 + 7) =
           (&UNK_007c809f)[lVar17] ^ (&DAT_007c8110)[(uint)lVar17 - 1 & 6] ^ bVar15;
      *(byte *)((long)&uStack_58 + lVar17) =
           (&UNK_007c80a0)[lVar17] ^ (&DAT_007c8110)[(uint)lVar17 & 7] ^ bVar15 + 0x1d;
      lVar17 = lVar17 + 2;
      bVar15 = bVar15 + 0x3a;
    } while (lVar17 != 0x21);
    bStack_f8 = DAT_007c80c0 ^ DAT_007c8110 ^ 0x13;
    bStack_f7 = DAT_007c80c1 ^ 0x30 ^ DAT_007c8111;
    bStack_f6 = DAT_007c80c2 ^ 0x4d ^ DAT_007c8112;
    bStack_f5 = DAT_007c80c3 ^ 0x6a ^ DAT_007c8113;
    bStack_f4 = DAT_007c80c4 ^ 0x87 ^ DAT_007c8114;
    bStack_f3 = DAT_007c80c5 ^ 0xa4 ^ DAT_007c8115;
    bStack_f2 = DAT_007c80c6 ^ 0xc1 ^ DAT_007c8116;
    bStack_f1 = DAT_007c80c7 ^ 0xde ^ DAT_007c8117;
    bStack_f0 = DAT_007c80c8 ^ 0xfb ^ DAT_007c8110;
    bStack_ef = DAT_007c80c9 ^ 0x18 ^ DAT_007c8111;
    bStack_ee = DAT_007c80ca ^ 0x35 ^ DAT_007c8112;
    bStack_ed = DAT_007c80cb ^ 0x52 ^ DAT_007c8113;
    bStack_ec = DAT_007c80cc ^ 0x6f ^ DAT_007c8114;
    bStack_eb = DAT_007c80cd ^ 0x8c ^ DAT_007c8115;
    bStack_ea = DAT_007c80ce ^ 0xa9 ^ DAT_007c8116;
    bStack_e9 = DAT_007c80cf ^ 0xc6 ^ DAT_007c8117;
    uStack_108 = 0;
    uStack_100 = 0;
    ppppppplStack_118 = (long *******)0x0;
    uStack_110 = 0;
    ppppppplStack_128 = (long *******)0x0;
    ppppppplStack_120 = (long *******)0x0;
    ppppppplStack_138 = (long *******)0x0;
    ppppppplStack_130 = (long *******)0x0;
    ppppppplVar10 = (long *******)0x40;
    if (ppppppplStack_88 < (long *******)0x40) {
      ppppppplVar10 = ppppppplStack_88;
    }
    thunk_FUN_0072f290(&ppppppplStack_138,ppppppplStack_90,ppppppplVar10);
    uStack_64 = 0;
    uVar7 = FUN_00247bf0();
    uVar8 = FUN_00247b80();
    FUN_0024bf30(uVar7,uVar8,0,&uStack_58,&bStack_f8);
    FUN_002483b0(uVar7,&uStack_d8,&uStack_64,&ppppppplStack_138,0x40);
    FUN_0024a7d0(uVar7);
    ppppppplVar9 = ppppppplStack_88;
    ppppppplVar10 = ppppppplStack_90;
    lVar17 = 3;
    bVar15 = 0;
    do {
      bVar15 = (&UNK_007c80d0)[lVar17] ^ *(byte *)((long)&uStack_d8 + lVar17) |
               (&DAT_007c80cf)[lVar17] ^ *(byte *)((long)&uStack_e0 + lVar17 + 7) |
               (&DAT_007c80ce)[lVar17] ^ *(byte *)((long)&uStack_e0 + lVar17 + 6) |
               (&DAT_007c80cd)[lVar17] ^ *(byte *)((long)&uStack_e0 + lVar17 + 5) | bVar15;
      lVar17 = lVar17 + 4;
    } while (lVar17 != 0x43);
    if (bVar15 == 0) {
      ppppppplStack_c8 = (long *******)((ulong)ppppppplStack_c8 & 0xffffffffffffff00);
      ppppppplStack_d0 = (long *******)0x0;
      uStack_d8 = (long *******)&ppppppplStack_c8;
      FUN_006adb10(&uStack_d8,(undefined1 *)((long)ppppppplStack_88 + 0x22));
      if (((long *******)0x7fffffffffffffdc < ppppppplStack_d0) ||
         (FUN_006aef60(&uStack_d8,&UNK_007e517f,0x22),
         (long *******)(~(ulong)ppppppplStack_d0 + 0x7fffffffffffffff) < ppppppplVar9)) {
                    /* WARNING: Subroutine does not return */
        FUN_001ba660(&UNK_007c83d3);
      }
      FUN_006aef60(&uStack_d8,ppppppplVar10,ppppppplVar9);
      if (ppppppplStack_d0 == (long *******)0x7ffffffffffffffe) {
                    /* WARNING: Subroutine does not return */
        FUN_001ba660(&UNK_007c83d3);
      }
      puVar14 = (undefined8 *)FUN_006aef60(&uStack_d8,&UNK_007e2a60,1);
      ppppppplStack_138 = (long *******)*puVar14;
      ppppppplVar10 = (long *******)(puVar14 + 2);
      if (ppppppplStack_138 == ppppppplVar10) {
        ppppppplVar9 = (long *******)puVar14[1];
        ppppppplStack_138 = (long *******)&ppppppplStack_128;
        thunk_FUN_0072f290(&ppppppplStack_128,ppppppplVar10,(undefined1 *)((long)ppppppplVar9 + 1));
      }
      else {
        ppppppplStack_128 = (long *******)puVar14[2];
        ppppppplVar9 = (long *******)puVar14[1];
      }
      *puVar14 = ppppppplVar10;
      *(undefined1 *)(puVar14 + 2) = 0;
      puVar14[1] = 0;
      ppppppplStack_130 = ppppppplVar9;
      FUN_001bedf0(lStack_98,&ppppppplStack_138);
      if ((long ********)ppppppplStack_138 != &ppppppplStack_128) {
        thunk_FUN_0072db30(ppppppplStack_138,(undefined1 *)((long)ppppppplStack_128 + 1));
      }
      if ((long ********)uStack_d8 != &ppppppplStack_c8) {
        thunk_FUN_0072db30(uStack_d8,(undefined1 *)((long)ppppppplStack_c8 + 1));
      }
    }
  }
  ppppppplVar9 = ppppppplStack_90;
  ppppppplVar10 = appppppplStack_80[0];
  if ((long ********)ppppppplStack_90 == appppppplStack_80) {
    return;
  }
LAB_001c488b:
  thunk_FUN_0072db30(ppppppplVar9,(undefined1 *)((long)ppppppplVar10 + 1));
  return;
}

