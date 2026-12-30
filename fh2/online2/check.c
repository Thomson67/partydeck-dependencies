/* GPL-3.0. Exercise the same state predicates as the compiled plugin. */
#include <assert.h>
#include <stdio.h>
#include "internet.h"

/* Run the actual startup worker against an in-memory clock and relay. */
typedef unsigned long DWORD;
typedef unsigned long long ULONGLONG;
static int g_autoServer = 1, g_inputScript[1], g_hostState, g_localPort = 5101;
static int pd_consumed, pd_try_wgi, pd_mode, pd_start_until, pd_internet, pd_guest;
static int g_hostAddress[1], outcome, starts, retries, handoffs, tick;
static int InterlockedExchange(int *dest, int value) { int old = *dest; *dest = value; return old; }
static void online_host(void) { ++starts; g_hostState = 1; }
static int pd_pending(void) { return pd_mode && !pd_consumed; }
static int pd_wgi_install(void) { return 1; }
static ULONGLONG GetTickCount64(void) { return tick; }
static int tcp_port_open(const char *ip, int port, int timeout) {
  assert(ip[0] == '1' && port == 5101 && timeout == 250);
  return ++retries >= 2;
}
static void Sleep(int ms) {
  tick += ms;
  if (tick >= 1000) { g_hostState = outcome; g_hostAddress[0] = outcome == 3; }
  if (pd_pending()) {
    assert(pd_mode == pd_internet);
    if (pd_guest) assert(!starts && !retries);
    else assert(g_hostState == 3 && retries >= 2);
    ++handoffs;
    pd_consumed = pd_mode;
  }
}
#define logf(...) ((void)0)
#include "internet.c"

int main(void) {
  for (int mode = -1; mode <= 4; ++mode)
    for (int conditions = 0; conditions < 32; ++conditions) {
      int request = pd_online_request(mode, conditions & 1, conditions & 2,
                                     conditions & 4, conditions & 8, conditions & 16);
      assert(request == (conditions == 9 && (mode == 1 || mode == 2) ? mode : 0));
    }
  for (int state = -2; state <= 3; ++state) {
    for (int flags = 0; flags < 8; ++flags) {
      int ready = pd_online_ready(state, flags & 1, flags & 2, flags & 4);
      if (state <= 0 || (flags & 4)) assert(ready == -1);
      else assert(ready == (state == 3 && flags == 3));
    }
    for (int mode = -2; mode <= 5; ++mode) {
      assert(!pd_online_pause(state, mode, 1, 0) && !pd_online_pause(state, mode, 1, 1));
      assert(pd_online_pause(state, mode, 0, 0) == (state == 3 && mode == 2));
      assert(pd_online_pause(state, mode, 0, 1) == (mode == 2));
    }
  }
  for (pd_internet = 1; pd_internet <= 2; ++pd_internet) {
    for (outcome = -2; outcome <= 3; ++outcome) {
      g_hostAddress[0] = g_hostState = starts = retries = handoffs = tick = pd_consumed = pd_mode = 0;
      pd_start_internet();
      pd_start_internet();
      assert(starts == 1 && pd_consumed == pd_internet);
      assert(handoffs == (outcome == 3 ? 1 : 0));
      assert(tick <= 300000);
    }
  }
  for (int mode = -1; mode <= 4; ++mode)
    for (int flags = 0; flags < 32; ++flags)
      assert(pd_online_join(mode, flags & 1, flags & 2, flags & 4, flags & 8, flags & 16) ==
          (flags == 1 && (mode == 1 || mode == 2) ? mode : 0));
  for (pd_internet = 1; pd_internet <= 2; ++pd_internet) {
    pd_guest = pd_internet;
    g_autoServer = g_hostState = starts = retries = handoffs = tick = pd_consumed = pd_mode = 0;
    pd_start_internet();
    pd_start_internet();
    assert(!starts && !retries && handoffs == 1 && pd_consumed == pd_internet);
  }
  puts("Internet host and guest, paired agent, session, relay and activity guards passed.");
  return 0;
}
