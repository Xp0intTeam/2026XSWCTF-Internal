#include <stdio.h>
#include <ctype.h>
#include <stdlib.h>
#include <string.h>
const unsigned char rcon[] = {0x00, 0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1b, 0x36};
char secret_key[16], flag[800], msg[1000];
unsigned char round_keys[44][4], enc[1024];
FILE *random_device;
void random_device_init()
{
	random_device = fopen("/dev/random", "rb");
	if (random_device == NULL)
	{
		perror("open /dev/random");
		exit(0x10);
	}
	return;
}
void random_device_finish()
{
	if (fclose(random_device))
	{
		perror("close /dev/random");
		exit(0x11);
	}
	return;
}
void random_bytes(void *const dest, const size_t len)
{
	if (fread(dest, 1, len, random_device) != len)
	{
		perror("read from random device");
		exit(0x20);
	}
	return;
}
void get_flag(const char *const path)
{
	FILE *const file = fopen(path, "r");
	if (file == NULL)
	{
		char *const info = malloc(sizeof(char) * (strlen(path) + 16));
		strcpy(info, "open \"");
		strcat(info, path);
		strcat(info, "\"");
		perror(info);
		free(info);
		exit(0x30);
	}
	if (fgets(flag, sizeof(flag) / sizeof(char), file) - flag == sizeof(flag) / sizeof(char))
	{
		fputs("read flag: flag too long\n", stderr);
		exit(0x31);
	}
	const size_t len_flag = strcspn(flag, "\r\n");
	if (len_flag == 0)
	{
		fputs("read flag: no flag is found\n", stderr);
		exit(0x32);
	}
	if (strncmp(flag, "XSWCTF{", 7) || flag[len_flag - 1] != '}' || len_flag < 13)
	{
		fputs("read flag: invalid flag\n", stderr);
		exit(0x33);
	}
	for (size_t i = len_flag - 13; i < len_flag - 1; ++i)
		if (!isxdigit(flag[i]))
		{
			fputs("read flag: invalid flag\n", stderr);
			exit(0x33);
		}
	flag[len_flag] = '\0';
	if (fclose(file))
	{
		char *const info = malloc(sizeof(char) * (strlen(path) + 16));
		strcpy(info, "close \"");
		strcat(info, path);
		strcat(info, "\"");
		perror(info);
		free(info);
		exit(0x34);
	}
	return;
}
void key_expansion()
{
	for (unsigned i = 0; i < 4; ++i)
		for (unsigned j = 0; j < 4; ++j)
			round_keys[i][j] = secret_key[i * 4 + j];
	for (unsigned i = 4; i < 44; ++i)
		if (i % 4)
			for (unsigned j = 0; j < 4; ++j)
				round_keys[i][j] = round_keys[i - 4][j] ^ round_keys[i - 1][j];
		else
		{
			for (unsigned j = 0; j < 4; ++j)
				round_keys[i][j] = round_keys[i - 4][j] ^ round_keys[i - 1][(j + 1) % 4];
			round_keys[i][0] ^= rcon[i / 4];
		}
	return;
}
void add_round_key(unsigned char state[][4], const unsigned char round_key[][4])
{
	for (unsigned i = 0; i < 4; ++i)
		for (unsigned j = 0; j < 4; ++j)
			state[i][j] ^= round_key[i][j];
	return;
}
void shift_rows(unsigned char state[][4])
{
	unsigned char temp[4];
	for (unsigned i = 0; i < 4; ++i)
	{
		for (unsigned j = 0; j < 4; ++j)
			temp[j] = state[j][i];
		for (unsigned j = 0; j < 4; ++j)
			state[j][i] = temp[(i + j) % 4];
	}
	return;
}
unsigned char xtimes(const unsigned char val)
{
	return (val << 1) ^ (((signed char)(val) >> 7) & 0x1b);
}
void mix_columns(unsigned char state[][4])
{
	for (unsigned i = 0; i < 4; ++i)
	{
		unsigned char temp1[4], temp2[4];
		for (unsigned j = 0; j < 4; ++j)
			temp1[j] = state[i][j] ^ state[i][(j + 1) % 4];
		for (unsigned j = 0; j < 4; ++j)
			temp2[j] = xtimes(temp1[j]) ^ state[i][(j + 1) % 4] ^ temp1[(j + 2) % 4];
		for (unsigned j = 0; j < 4; ++j)
			state[i][j] = temp2[j];
	}
	return;
}
void aes_encrypt(unsigned char block[16])
{
	unsigned char state[4][4];
	for (unsigned i = 0; i < 16; ++i)
		state[i / 4][i % 4] = block[i];
	add_round_key(state, round_keys);
	for (unsigned round = 1; round <= 9; ++round)
	{
		shift_rows(state);
		mix_columns(state);
		add_round_key(state, round_keys + round * 4);
	}
	shift_rows(state);
	add_round_key(state, round_keys + 40);
	for (unsigned i = 0; i < 16; ++i)
		block[i] = state[i / 4][i % 4];
	return;
}
int main()
{
	const char endian_test[4] = {1, 2, 3, 4};
	if (*(const int *)(endian_test) != 0x04030201)
	{
		fputs("environment error: this program must run on a little-endian platform\n", stderr);
		exit(0x01);
	}
	random_device_init();
	get_flag("./flag");
	strcpy(msg, "2026");
	strcat(msg, flag);
	const size_t len_msg = strlen(msg);
	random_bytes(secret_key, 16);
	key_expansion();
	unsigned char iv[16];
	random_bytes(iv, 16);
	for (unsigned i = 0; i < 16; ++i)
		enc[i] = iv[i];
	unsigned char *p_enc = enc + 16;
	for (size_t i = 0; i < len_msg;)
	{
		aes_encrypt(iv);
		for (unsigned j = 0; j < 16 && i < len_msg; ++i, ++j)
			*(p_enc++) = msg[i] ^ iv[j];
	}
	for (const unsigned char *i = enc; i != p_enc; ++i)
		printf("%02hhx", *i);
	putchar('\n');
	random_device_finish();
	return 0;
}