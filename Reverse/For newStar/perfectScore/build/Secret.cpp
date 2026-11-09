/*
    perfectScore - a modified Bastet, challenge source
    (c) 2026 xswctf <challenge author>

    This program is free software: you can redistribute it and/or modify
    it under the terms of the GNU General Public License as published by
    the Free Software Foundation, either version 3 of the License, or
    (at your option) any later version.

    This program is distributed in the hope that it will be useful,
    but WITHOUT ANY WARRANTY; without even the implied warranty of
    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
    GNU General Public License for more details.

    You should have received a copy of the GNU General Public License
    along with this program.  If not, see <http://www.gnu.org/licenses/>.
 */

#include "Secret.hpp"
#include "secret_data.h"

#include <openssl/evp.h>

#include <algorithm>
#include <cstring>

namespace Bastet{
  namespace{
    ///the one and only score that is good enough for the champion
    const int kTargetScore=SECRET_TARGET_SCORE;

    ///the key material is masked with a salt taken from the score, so it can
    ///only be unmasked at the exact right score. The score is read through a
    ///volatile so that the optimiser doesn't fold it back into the constants.
    unsigned char Salt(int points, int shift){
      volatile int held=points;
      return (unsigned char)(held>>shift);
    }

    ///unmasks a stored blob. The blobs are declared volatile (see gen_secret.py)
    ///so that the optimiser leaves them alone in .rodata instead of folding the
    ///key material into the code.
    void Deobfuscate(unsigned char *out, const volatile unsigned char *blob, size_t length, unsigned char salt){
      for(size_t i=0;i<length;i++)
        out[i]=blob[i]^kSecretMask[i%sizeof(kSecretMask)]^(unsigned char)(salt+i*0x1d);
    }

    ///chacha20(candidate padded with zeroes) == kSecretCiphertext ?
    bool IsTheFlag(int points, const std::string &candidate){
      unsigned char key[32], iv[16];
      Deobfuscate(key,kSecretKey,sizeof key,Salt(points,0));
      Deobfuscate(iv,kSecretIv,sizeof iv,Salt(points,8));

      unsigned char plain[SECRET_LEN];
      memset(plain,0,sizeof plain);
      memcpy(plain,candidate.data(),std::min(candidate.size(),sizeof plain));

      unsigned char cipher[SECRET_LEN];
      int outl=0;
      EVP_CIPHER_CTX *ctx=EVP_CIPHER_CTX_new();
      EVP_EncryptInit_ex(ctx,EVP_chacha20(),NULL,key,iv);
      EVP_EncryptUpdate(ctx,cipher,&outl,plain,sizeof plain);
      EVP_CIPHER_CTX_free(ctx);

      unsigned char difference=0;
      for(size_t i=0;i<SECRET_LEN;i++)
        difference|=cipher[i]^kSecretCiphertext[i];
      return difference==0;
    }
  }

  bool ChampionCheck(int points, const std::string &name){
    if(points!=kTargetScore) //no point in looking at the name at all
      return false;
    return IsTheFlag(points,name);
  }
}
