/* PartyDeck online host, GPL-3.0. Only an explicit, paired P1 host can arm the session. */
static int pd_online_request(int activity, int empty_target, int lan, int split, int paired, int scripted) {
  return (activity == 1 || activity == 2) && empty_target && !lan && !split && paired && !scripted ? activity : 0;
}

/* Return 1 once the tunnel and local relay are both ready, 0 to wait, -1 to stop. */
static int pd_online_ready(int state, int has_address, int local_ready, int consumed) {
  if (state <= 0 || consumed) return -1;
  return state == 3 && has_address && local_ready;
}

static int pd_online_pause(int state, int mode, int joined) {
  return state == 3 && mode == 2 && !joined;
}
