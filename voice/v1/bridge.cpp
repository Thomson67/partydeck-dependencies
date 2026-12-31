// PartyDeck Voice - direct IPv4 sessions. All API calls on the control thread.
#include <steam/steamnetworkingsockets.h>
#include <steam/isteamnetworkingutils.h>
#ifdef _WIN32
#define API extern "C" __declspec(dllexport)
#else
#define API extern "C" __attribute__((visibility("default")))
#endif

static ISteamNetworkingSockets *net;
static HSteamListenSocket listener;
static HSteamNetPollGroup group;
static HSteamNetConnection connected[12];
static uint32 allowed[12];
static int nallowed;
static bool client,finished;

// Extend the host allowlist only after the control thread has verified a
// room invitation. GNS still requires encryption and the voice handshake.
API int pd_admit(uint32 ip) {
    if(!listener || client || !ip)return 0;
    for(int i=0;i<nallowed;i++)if(allowed[i]==ip)return 1;
    if(nallowed>=12)return 0;
    allowed[nallowed++]=ip;
    return 1;
}

API void pd_drop(uint32 id) {
    for(auto &c:connected) if(c==id)c=0;
    net->CloseConnection(id,1000,"PartyDeck Voice",false);
    if(client)finished=true;
}
static void status(SteamNetConnectionStatusChangedCallback_t *s) {
    auto id=s->m_hConn;
    auto &info=s->m_info;
    switch(info.m_eState) {
    case k_ESteamNetworkingConnectionState_Connecting:
        if(info.m_hListenSocket) {
            bool permitted=false;
            for(int i=0;i<nallowed;i++)
                if(allowed[i]==info.m_addrRemote.GetIPv4())permitted=true;
            if(!permitted || net->AcceptConnection(id)!=k_EResultOK)pd_drop(id);
        }
        break;
    case k_ESteamNetworkingConnectionState_Connected:
        if(!(info.m_nFlags & k_nSteamNetworkConnectionInfoFlags_Unencrypted) &&
           net->SetConnectionPollGroup(id,group)) {
            for(auto &c:connected) if(!c) {c=id;return;}
        }
        pd_drop(id);
        break;
    case k_ESteamNetworkingConnectionState_ClosedByPeer:
    case k_ESteamNetworkingConnectionState_ProblemDetectedLocally:
        pd_drop(id); break;
    default: break;
    }
}
API int pd_start(uint32 ip,int port,const uint32 *acl,int count,char *error) {
    if(net||count<0||count>12||!ip||port<1024||port>65535)return -1;
    SteamNetworkingErrMsg buf={};
    if(!GameNetworkingSockets_Init(nullptr,buf)) {memcpy(error,buf,sizeof(buf));return -2;}
    net=SteamNetworkingSockets();
    nallowed=count;client=!count;
    for(int i=0;i<count;i++)allowed[i]=acl[i];
    group=net->CreatePollGroup();
    if(!group)return -3;
    SteamNetworkingIPAddr addr; addr.SetIPv4(ip,(uint16)port);
    SteamNetworkingConfigValue_t opt[6];
    opt[0].SetPtr(k_ESteamNetworkingConfig_Callback_ConnectionStatusChanged,(void*)status);
    opt[1].SetInt32(k_ESteamNetworkingConfig_Unencrypted,0);
    opt[2].SetInt32(k_ESteamNetworkingConfig_IP_AllowWithoutAuth,1); // no platform identity; room authentication in voice.py
    opt[3].SetInt32(k_ESteamNetworkingConfig_TimeoutInitial,5000);
    opt[4].SetInt32(k_ESteamNetworkingConfig_TimeoutConnected,5500);
    opt[5].SetInt32(k_ESteamNetworkingConfig_SendBufferSize,32768);
    if(client)return net->ConnectByIPAddress(addr,6,opt)?0:-4;
    listener=net->CreateListenSocketIP(addr,6,opt);
    return listener?0:-5;
}
API int pd_poll(uint32 *ids) {
    net->RunCallbacks();
    if(finished)return -1;
    int n=0;
    for(auto c:connected)if(c)ids[n++]=c;
    return n;
}
API int pd_recv(uint32 *id,void *dst,int cap) {
    SteamNetworkingMessage_t *msg=nullptr;
    int n=net->ReceiveMessagesOnPollGroup(group,&msg,1);
    if(n<=0)return n;
    *id=msg->m_conn;
    int len=msg->m_cbSize;
    if(len>0 && len<=cap)memcpy(dst,msg->m_pData,len); else len=-2;
    msg->Release();
    return len;
}
API int pd_send(uint32 id,const void *src,int size,int ctrl) {
    int flags=ctrl?k_nSteamNetworkingSend_ReliableNoNagle:k_nSteamNetworkingSend_UnreliableNoDelay;
    return net->SendMessageToConnection(id,src,size,flags,nullptr)==k_EResultOK;
}
API int pd_ping(uint32 id) {
    SteamNetConnectionRealTimeStatus_t s={};
    if(net->GetConnectionRealTimeStatus(id,&s,0,nullptr)!=k_EResultOK)return -1;
    return s.m_nPing;
}
API void pd_stop() {
    if(!net)return;
    for(auto c:connected)if(c)pd_drop(c);
    if(listener)net->CloseListenSocket(listener);
    if(group)net->DestroyPollGroup(group);
    GameNetworkingSockets_Kill();
    listener=group=0;net=nullptr;finished=false;
}
