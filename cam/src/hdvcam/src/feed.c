/* hdcam-vcam-feed: Highlight-Desk Cam
 * Liest Rohbilder von stdin und schreibt sie in den gemeinsamen Speicher
 * der virtuellen Kamera "Highlight-Desk Cam".
 *
 * Aufruf: hdcam-vcam-feed.exe FORMAT BREITE HOEHE FPS
 *   FORMAT: NV12, YUY2 oder BGRX
 *
 * Exit-Codes: 0 Ende der Eingabe, 2 falsche Argumente,
 *             3 Kamera schon von einem anderen Programm belegt
 */
#include <windows.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <fcntl.h>
#include <io.h>
#include "shared-memory-queue.h"

static CRITICAL_SECTION cs;
static uint8_t *latest;  /* NV12 */
static volatile LONG have_frame = 0;
static volatile LONG in_done = 0;
static int W, H;
static char fmt[8];

static inline uint8_t clamp8(int v) { return (uint8_t)(v < 0 ? 0 : (v > 255 ? 255 : v)); }

static void bgrx_to_nv12(const uint8_t *in, uint8_t *out)
{
	uint8_t *y = out, *uv = out + W * H;
	for (int j = 0; j < H; j++) {
		const uint8_t *p = in + (size_t)j * W * 4;
		uint8_t *yl = y + (size_t)j * W;
		for (int i = 0; i < W; i++) {
			int b = p[4 * i], g = p[4 * i + 1], r = p[4 * i + 2];
			yl[i] = clamp8(((66 * r + 129 * g + 25 * b + 128) >> 8) + 16);
		}
	}
	for (int j = 0; j < H / 2; j++) {
		const uint8_t *p0 = in + (size_t)(2 * j) * W * 4;
		const uint8_t *p1 = p0 + (size_t)W * 4;
		uint8_t *o = uv + (size_t)j * W;
		for (int i = 0; i < W / 2; i++) {
			int b = p0[8 * i] + p0[8 * i + 4] + p1[8 * i] + p1[8 * i + 4];
			int g = p0[8 * i + 1] + p0[8 * i + 5] + p1[8 * i + 1] + p1[8 * i + 5];
			int r = p0[8 * i + 2] + p0[8 * i + 6] + p1[8 * i + 2] + p1[8 * i + 6];
			b /= 4; g /= 4; r /= 4;
			o[2 * i] = clamp8(((-38 * r - 74 * g + 112 * b + 128) >> 8) + 128);
			o[2 * i + 1] = clamp8(((112 * r - 94 * g - 18 * b + 128) >> 8) + 128);
		}
	}
}

static void yuy2_to_nv12(const uint8_t *in, uint8_t *out)
{
	uint8_t *y = out, *uv = out + W * H;
	for (int j = 0; j < H; j++) {
		const uint8_t *p = in + (size_t)j * W * 2;
		uint8_t *yl = y + (size_t)j * W;
		for (int i = 0; i < W; i++)
			yl[i] = p[2 * i];
	}
	for (int j = 0; j < H / 2; j++) {
		const uint8_t *p0 = in + (size_t)(2 * j) * W * 2;
		const uint8_t *p1 = p0 + (size_t)W * 2;
		uint8_t *o = uv + (size_t)j * W;
		for (int i = 0; i < W / 2; i++) {
			o[2 * i] = (uint8_t)((p0[4 * i + 1] + p1[4 * i + 1] + 1) / 2);
			o[2 * i + 1] = (uint8_t)((p0[4 * i + 3] + p1[4 * i + 3] + 1) / 2);
		}
	}
}

static int read_full(uint8_t *buf, size_t n)
{
	size_t got = 0;
	while (got < n) {
		int r = _read(0, buf + got, (unsigned)((n - got) > (1 << 20) ? (1 << 20) : (n - got)));
		if (r <= 0)
			return 0;
		got += (size_t)r;
	}
	return 1;
}

static DWORD WINAPI reader(LPVOID arg)
{
	(void)arg;
	size_t in_size;
	if (!strcmp(fmt, "BGRX"))
		in_size = (size_t)W * H * 4;
	else if (!strcmp(fmt, "YUY2"))
		in_size = (size_t)W * H * 2;
	else
		in_size = (size_t)W * H * 3 / 2;

	uint8_t *in = malloc(in_size);
	uint8_t *conv = malloc((size_t)W * H * 3 / 2);
	if (!in || !conv) {
		InterlockedExchange(&in_done, 1);
		return 0;
	}

	while (read_full(in, in_size)) {
		if (!strcmp(fmt, "BGRX"))
			bgrx_to_nv12(in, conv);
		else if (!strcmp(fmt, "YUY2"))
			yuy2_to_nv12(in, conv);
		else
			memcpy(conv, in, (size_t)W * H * 3 / 2);

		EnterCriticalSection(&cs);
		memcpy(latest, conv, (size_t)W * H * 3 / 2);
		LeaveCriticalSection(&cs);
		InterlockedExchange(&have_frame, 1);
	}
	InterlockedExchange(&in_done, 1);
	return 0;
}

int main(int argc, char **argv)
{
	if (argc < 5) {
		fprintf(stderr, "Aufruf: hdcam-vcam-feed NV12|YUY2|BGRX BREITE HOEHE FPS\n");
		return 2;
	}
	strncpy(fmt, argv[1], sizeof(fmt) - 1);
	W = atoi(argv[2]);
	H = atoi(argv[3]);
	int fps = atoi(argv[4]);
	if (W < 16 || H < 16 || W > 4096 || H > 4096 || (W % 2) || (H % 2) || fps < 1 || fps > 120 ||
	    (strcmp(fmt, "NV12") && strcmp(fmt, "YUY2") && strcmp(fmt, "BGRX"))) {
		fprintf(stderr, "Ungueltige Argumente\n");
		return 2;
	}
	_setmode(0, _O_BINARY);

	uint64_t interval = 10000000ULL / (uint64_t)fps;
	video_queue_t *vq = video_queue_create((uint32_t)W, (uint32_t)H, interval);
	if (!vq) {
		fprintf(stderr, "Kamera Highlight-Desk Cam ist schon von einem anderen Programm belegt\n");
		return 3;
	}
	fprintf(stderr, "Kamera bereit: %s %dx%d %d fps\n", fmt, W, H, fps);

	InitializeCriticalSection(&cs);
	latest = calloc(1, (size_t)W * H * 3 / 2);
	uint8_t *out = malloc((size_t)W * H * 3 / 2);
	HANDLE th = CreateThread(NULL, 0, reader, NULL, 0, NULL);

	timeBeginPeriod(1);
	LARGE_INTEGER freq, start, now;
	QueryPerformanceFrequency(&freq);
	QueryPerformanceCounter(&start);
	uint64_t n = 0;

	while (!in_done) {
		if (have_frame) {
			EnterCriticalSection(&cs);
			memcpy(out, latest, (size_t)W * H * 3 / 2);
			LeaveCriticalSection(&cs);
			uint8_t *data[2] = {out, out + W * H};
			uint32_t linesize[2] = {(uint32_t)W, (uint32_t)W};
			QueryPerformanceCounter(&now);
			uint64_t ts = (uint64_t)((now.QuadPart - start.QuadPart) * 10000000.0 / freq.QuadPart);
			video_queue_write(vq, data, linesize, ts);
		}
		n++;
		/* naechster Zeitpunkt */
		for (;;) {
			QueryPerformanceCounter(&now);
			double el = (double)(now.QuadPart - start.QuadPart) / freq.QuadPart;
			double target = (double)n / fps;
			if (el >= target || in_done)
				break;
			double ms = (target - el) * 1000.0;
			Sleep(ms > 2 ? (DWORD)(ms - 1) : 0);
		}
	}

	video_queue_close(vq);
	timeEndPeriod(1);
	(void)th;
	fprintf(stderr, "Eingabe beendet\n");
	return 0;
}
