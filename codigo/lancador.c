// Lançador nativo do Greenbeard.app: abre o Python como processo filho e espera.
// Sendo um executável de verdade do app, o macOS confere a permissão de Acessibilidade do "Greenbeard".
// Devolve o código de saída do Python: 0 = você escolheu Sair (o macOS não reabre);
// erro ou travamento = diferente de 0 (o LaunchAgent reabre sozinho).
#include <spawn.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <fcntl.h>
#include <unistd.h>
#include <sys/wait.h>
#include <mach-o/dyld.h>
#include <libgen.h>
extern char **environ;
static pid_t filho = 0;
static void repassa(int s) { if (filho > 0) kill(filho, s); }
int main(void) {
    char exe[4096]; uint32_t n = sizeof exe;
    if (_NSGetExecutablePath(exe, &n) != 0) return 1;
    char real[4096]; realpath(exe, real);
    char *macos = dirname(real);                       // .../Contents/MacOS
    char script[4096]; (void)macos; snprintf(script, sizeof script, "%s/Library/Application Support/Greenbeard/greenbeard.py", getenv("HOME"));
    const char *home = getenv("HOME"); if (!home) return 1;
    char py[4096]; snprintf(py, sizeof py, "%s/Library/Application Support/Greenbeard/venv/bin/python", home);
    char log[4096]; snprintf(log, sizeof log, "%s/Library/Logs/Greenbeard.log", home);
    posix_spawn_file_actions_t fa; posix_spawn_file_actions_init(&fa);
    posix_spawn_file_actions_addopen(&fa, 1, log, O_WRONLY | O_CREAT | O_APPEND, 0644);
    posix_spawn_file_actions_adddup2(&fa, 1, 2);
    char *args[] = {py, script, NULL};
    signal(SIGTERM, repassa); signal(SIGINT, repassa);
    if (posix_spawn(&filho, py, &fa, NULL, args, environ) != 0) return 1;
    int st; while (waitpid(filho, &st, 0) < 0) {}
    if (WIFEXITED(st)) return WEXITSTATUS(st);
    return 1;  // morreu por sinal/travamento
}
