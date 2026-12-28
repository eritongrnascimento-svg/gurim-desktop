/* Lançador da tela de bloqueio do Gurim Desktop.
 *
 * O compositor só deixa trancar a tela um programa da lista "autorizados", conferido pelo arquivo. Um script em Python seria
 * "o Python inteiro"; por isso este programa pequeno, que só sabe rodar um script, sempre o mesmo, do sistema.
 * O ambiente recebido é descartado, fora o necessário: nenhuma variável pode carregar código de fora aqui dentro.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#ifndef SCRIPT
#define SCRIPT "/usr/lib/gurim-desktop/bloqueio.py"
#endif
int Py_BytesMain(int argc, char **argv);
extern char **environ;

static int serve(const char *v) {
	static const char *const certas[] = {"HOME=", "USER=", "LOGNAME=", "LANG=", "LANGUAGE=", "LC_ALL=", "LC_TIME=", "LC_MESSAGES=", "TZ=",
		"WAYLAND_DISPLAY=", "DBUS_SESSION_BUS_ADDRESS=", "XDG_RUNTIME_DIR=", "XDG_CONFIG_HOME=", "XDG_SEAT_PATH=", NULL};
	for (int i = 0; certas[i]; i++)
		if (strncmp(v, certas[i], strlen(certas[i])) == 0) return 1;
	return 0;
}

int main(void) {
	static char *limpo[32];
	int n = 0;
	for (char **v = environ; *v && n < 26; v++)
		if (serve(*v)) limpo[n++] = *v;
	limpo[n++] = "PATH=/usr/bin:/bin";
	limpo[n++] = "GSK_RENDERER=cairo"; /* abre mais rápido e não depende da placa de vídeo */
	limpo[n++] = "GDK_BACKEND=wayland";
	limpo[n++] = "GDK_DEBUG=no-portals"; /* não espera outro serviço para trancar */
	limpo[n] = NULL;
	environ = limpo;
	char *args[] = {"/usr/bin/python3", "-I", "-B", SCRIPT, NULL};
	return Py_BytesMain(4, args);
}
