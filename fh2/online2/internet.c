/* Included from plugin/menu.c. Use the same host service and session as My server > Join. */
static DWORD pd_start_internet(void) {
  if ((!pd_guest && !g_autoServer) || pd_consumed || g_inputScript[0]) return 0;
  if (pd_guest) {
    logf("PartyDeck: Internet guest waiting for free roam (%d)", pd_internet);
    InterlockedExchange(&pd_mode, pd_internet);
  } else if (!g_hostState) online_host();
  int wgi_installed = 0, ready = 0;
  ULONGLONG deadline = GetTickCount64() + 300000;
  while (!pd_consumed && GetTickCount64() < deadline) {
    int state = g_hostState;
    if (!pd_guest && state == 3 && !ready) ready = tcp_port_open("127.0.0.1", g_localPort, 250);
    int status = pd_guest ? 1 : pd_online_ready(state, g_hostAddress[0] != 0, ready, pd_consumed);
    if (status < 0) break;
    if (status > 0) {
      if (!pd_mode) {
        logf("PartyDeck: playit tunnel and local relay ready, activity %d", pd_internet);
        InterlockedExchange(&pd_mode, pd_internet);
      }
      if (InterlockedExchange(&pd_try_wgi, 0) && !wgi_installed && pd_pending())
        wgi_installed = pd_wgi_install();
    }
    Sleep(250);
  }
  if (!pd_consumed) {
    InterlockedExchange(&pd_consumed, pd_internet);
    InterlockedExchange(&pd_start_until, 0);
    logf("PartyDeck: automatic online session unavailable, use Social");
  }
  return 0;
}
