/*
    test_net.c - PS5JustDance
    Host test for the web controller listeners: runs the real network thread
    and talks to it with curl over HTTP and HTTPS (self-signed, hence -k).
*/

#include <assert.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <unistd.h>

#include "net.h"

/* Mock log_write for host tests */
void log_write(const char *fmt, ...) { (void)fmt; }

#define HTTP  "http://127.0.0.1:18080"
#define HTTPS "https://127.0.0.1:18443"
#define WS    "ws://127.0.0.1:18080/ws"
#define WSS   "wss://127.0.0.1:18443/ws"
#define PROBE "python3 tests/ws_probe.py"

static bool connected(int player) {
    stub_controller_state_t st[SCE_MOVE_MAX_PLAYERS];
    net_snapshot_controllers(st, NULL);
    return st[player].connected != 0;
}

static bool wait_pad(int player, uint32_t want_pad) {
    for (int i = 0; i < 100; i++) {
        stub_controller_state_t st[SCE_MOVE_MAX_PLAYERS];
        net_snapshot_controllers(st, NULL);
        if (st[player].connected && (st[player].pad_buttons & 0xFFFFu) == want_pad)
            return true;
        usleep(20000);
    }
    return false;
}

/* Connects a probe in the background, then publishes rumble while it is listening. */
static int feedback_broadcast(int player, uint32_t pad, int value) {
    char pb[8], pp[8], pv[8];
    snprintf(pb, sizeof(pb), "%d", player);
    snprintf(pp, sizeof(pp), "%u", pad);
    snprintf(pv, sizeof(pv), "%d", value);
    pid_t pid = fork();
    if (pid == 0) {
        execlp("python3", "python3", "tests/ws_probe.py", WSS, "--player", pb, "--pad", pp,
               "--expect-feedback", pv, (char *)NULL);
        _exit(127);
    }
    if (pid < 0)
        return -1;
    usleep(300000);
    stub_controller_state_t fb[SCE_MOVE_MAX_PLAYERS];
    memset(fb, 0, sizeof(fb));
    fb[player].vibration = (uint8_t)value;
    fb[player].led_r = 12;
    fb[player].led_g = 34;
    fb[player].led_b = 56;
    net_set_game_feedback(fb);
    int status = 0;
    if (waitpid(pid, &status, 0) != pid)
        return -1;
    memset(fb, 0, sizeof(fb));
    net_set_game_feedback(fb);
    return WIFEXITED(status) ? WEXITSTATUS(status) : -1;
}

int main(void) {
    signal(SIGPIPE, SIG_IGN);

    config_t cfg;
    memset(&cfg, 0, sizeof(cfg));
    cfg.udp_port = 19052;
    cfg.web_port = 18080;
    cfg.https_port = 18443;
    cfg.controller_timeout_ms = 5000;
    cfg.accel_scale = 1.0f;
    assert(net_start(&cfg) == 0);
    usleep(200000);

    /* HTTPS serves the page, which is larger than one read and ends by closing. */
    assert(system("curl -skf -m 5 " HTTPS "/ | grep -q 'applyLang();'") == 0);
    assert(system("curl -skf -m 5 " HTTPS "/ | python3 tests/ui_check.py") == 0);

    /* PWA manifest and embedded icons are served over HTTPS. */
    assert(system("curl -skf -m 5 -D - -o /dev/null " HTTPS "/manifest.webmanifest"
                  " | grep -qi 'content-type: application/manifest+json'") == 0);
    assert(system("curl -skf -m 5 " HTTPS "/manifest.webmanifest"
                  " | grep -q '\"short_name\":\"PS5JUSTD\"'") == 0);
    assert(system("curl -skf -m 5 -o /dev/null -w '%{http_code} %{content_type} %{size_download}' "
                  HTTPS "/apple-touch-icon.png | grep -Eq '^200 image/png [1-9][0-9]+$'") == 0);
    assert(system("curl -skf -m 5 -o /dev/null -w '%{http_code} %{content_type} %{size_download}' "
                  HTTPS "/icon-192.png | grep -Eq '^200 image/png [1-9][0-9]+$'") == 0);
    assert(system("curl -skf -m 5 -o /dev/null -w '%{http_code} %{content_type} %{size_download}' "
                  HTTPS "/icon-512.png | grep -Eq '^200 image/png [1-9][0-9]+$'") == 0);

    /* Two motion requests share one TLS session: the second transfer makes 0 new connections. */
    assert(system("curl -skf -m 5 -w '%{num_connects}' '" HTTPS "/api/m?p=1&az=9.8' '" HTTPS "/api/m?p=1&btn=4'"
                  " | grep -qx ok1ok0") == 0);
    assert(connected(1));

    /* A POST body is read up to its Content-Length. */
    assert(system("curl -skf -m 5 -d '{\"p\":3,\"az\":9.8}' " HTTPS "/api/motion | grep -qx ok") == 0);
    assert(connected(3));

    /* A client that speaks plain HTTP to the TLS port is dropped and the listener keeps working. */
    system("curl -s -m 2 http://127.0.0.1:18443/ >/dev/null");
    assert(system("curl -skf -m 5 '" HTTPS "/api/m?p=0' | grep -qx ok") == 0);

    /* The plain HTTP listener still behaves as before. */
    assert(system("curl -sf -m 5 " HTTP "/ | grep -q 'applyLang();'") == 0);
    assert(system("curl -sf -m 5 " HTTP "/ | python3 tests/ui_check.py") == 0);
    assert(system("curl -sf -m 5 -D - -o /dev/null " HTTP "/manifest.webmanifest"
                  " | grep -qi 'content-type: application/manifest+json'") == 0);
    assert(system("curl -sf -m 5 -o /dev/null -w '%{http_code} %{content_type}' "
                  HTTP "/apple-touch-icon.png | grep -qx '200 image/png'") == 0);
    assert(system("curl -sf -m 5 '" HTTP "/api/m?p=2' | grep -qx ok") == 0);
    assert(connected(2));

    /* WebSocket over plain HTTP: binary JDM1 input carries D-pad LEFT unchanged. */
    assert(system(PROBE " " WS " --player 2 --pad 128 --mode binary") == 0);
    assert(wait_pad(2, SCE_PAD_BUTTON_LEFT));

    /* WebSocket over HTTPS: JSON text input carries D-pad RIGHT unchanged. */
    assert(system(PROBE " " WSS " --player 3 --pad 32 --mode text") == 0);
    assert(wait_pad(3, SCE_PAD_BUTTON_RIGHT));

    /* In-game rumble feedback is pushed to an already connected WSS client. */
    assert(feedback_broadcast(1, SCE_PAD_BUTTON_LEFT, 200) == 0);

    /* Initial feedback snapshot is sent right when a new WSS client connects. */
    stub_controller_state_t fb[SCE_MOVE_MAX_PLAYERS];
    memset(fb, 0, sizeof(fb));
    fb[0].vibration = 173;
    net_set_game_feedback(fb);
    assert(system(PROBE " " WSS " --player 0 --pad 128 --expect-feedback 173") == 0);
    memset(fb, 0, sizeof(fb));
    net_set_game_feedback(fb);

    net_stop();
    printf("test_net: ok\n");
    return 0;
}
