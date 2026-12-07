// Lançador nativo do Greenbeard.app: abre o Python como processo filho e espera.
// Sendo um executável de verdade do app, o macOS confere a permissão de Acessibilidade do "Greenbeard".
// Devolve o código de saída do Python: 0 = você escolheu Sair (o macOS não reabre);
// erro ou travamento = diferente de 0 (o LaunchAgent reabre sozinho).
//
// Segurança: a permissão de Acessibilidade vale para tudo o que este lançador roda. Por isso ele só roda
// arquivos de /Library/Application Support/Greenbeard, que pertencem ao root e ninguém mais pode alterar
// (outro programa do seu usuário não consegue trocar o código e "herdar" a permissão). Ele confere isso
// antes de abrir, e passa ao Python um ambiente limpo (sem variáveis que injetam código, como PYTHONPATH
// ou DYLD_*), com o Python em modo isolado (-I).
#include <spawn.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <fcntl.h>
#include <unistd.h>
#include <pwd.h>
#include <sys/stat.h>
#include <sys/wait.h>

#define SISTEMA "/Library/Application Support/Greenbeard"

static pid_t filho = 0;
static void repassa(int s) { if (filho > 0) kill(filho, s); }

// dono root e sem escrita para grupo/outros (o próprio caminho e cada pasta acima dele)
static int seguro(const char *caminho) {
    char atual[1024];
    snprintf(atual, sizeof atual, "%s", caminho);
    for (;;) {
        struct stat st;
        if (lstat(atual, &st) != 0) return 0;
        if (st.st_uid != 0 || (st.st_mode & (S_IWGRP | S_IWOTH))) {
            // /Library e / podem ter grupo admin com escrita só com sticky bit; aceitamos o padrão do macOS
            if (!(S_ISDIR(st.st_mode) && st.st_uid == 0 && (st.st_mode & S_ISVTX))) return 0;
        }
        char *barra = strrchr(atual, '/');
        if (barra == NULL || barra == atual) return 1;
        *barra = '\0';
    }
}

int main(void) {
    struct passwd *pw = getpwuid(getuid());
    if (pw == NULL) return 1;
    char log[1024];
    snprintf(log, sizeof log, "%s/Library/Logs/Greenbeard.log", pw->pw_dir);
    const char *py = SISTEMA "/venv/bin/python";
    const char *script = SISTEMA "/greenbeard.py";
    if (!seguro(SISTEMA) || !seguro(script) || !seguro(SISTEMA "/venv") || !seguro(SISTEMA "/venv/lib") ||
        !seguro(SISTEMA "/venv/bin") || !seguro(SISTEMA "/venv/pyvenv.cfg")) {
        int f = open(log, O_WRONLY | O_CREAT | O_APPEND, 0600);
        if (f >= 0) {
            dprintf(f, "Greenbeard: arquivos do programa sem a proteção esperada (dono root, sem escrita de "
                       "outros) em " SISTEMA " — não abri. Reinstale o Greenbeard.\n");
            close(f);
        }
        return 0;  // 0: o LaunchAgent não fica tentando reabrir
    }

    // ambiente mínimo e conhecido
    char home[1100], user[300], logname[300], tmp[1100], tmpdir[1100];
    snprintf(home, sizeof home, "HOME=%s", pw->pw_dir);
    snprintf(user, sizeof user, "USER=%s", pw->pw_name);
    snprintf(logname, sizeof logname, "LOGNAME=%s", pw->pw_name);
    if (confstr(_CS_DARWIN_USER_TEMP_DIR, tmp, sizeof tmp) == 0) snprintf(tmp, sizeof tmp, "/tmp/");
    snprintf(tmpdir, sizeof tmpdir, "TMPDIR=%s", tmp);
    char *env[] = {home, user, logname, tmpdir, "PATH=/usr/bin:/bin:/usr/sbin:/sbin", "LANG=en_US.UTF-8", NULL};

    posix_spawn_file_actions_t fa;
    posix_spawn_file_actions_init(&fa);
    posix_spawn_file_actions_addopen(&fa, 1, log, O_WRONLY | O_CREAT | O_APPEND, 0600);
    posix_spawn_file_actions_adddup2(&fa, 1, 2);
    posix_spawn_file_actions_addopen(&fa, 0, "/dev/null", O_RDONLY, 0);
    char *args[] = {(char *)py, "-I", (char *)script, NULL};
    signal(SIGTERM, repassa);
    signal(SIGINT, repassa);
    if (chdir("/") != 0) return 1;
    if (posix_spawn(&filho, py, &fa, NULL, args, env) != 0) return 1;
    int st;
    while (waitpid(filho, &st, 0) < 0) {}
    if (WIFEXITED(st)) return WEXITSTATUS(st);
    return 1;  // morreu por sinal/travamento
}
