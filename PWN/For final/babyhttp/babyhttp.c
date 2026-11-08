#include <microhttpd.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>

#define PORT 9999
#define BUFSIZE 64

static int response(void *cls, 
                    struct MHD_Connection *conn,
                    const char *url,
                    const char *method,
                    const char *version,
                    const char *upload_data,
                    size_t *upload_data_size,
                    void **ptr) {
    if (0 != strcmp(method, "GET")) return MHD_NO;
    const char *name = MHD_lookup_connection_value(conn, MHD_GET_ARGUMENT_KIND, "name");
    const char *len_s = MHD_lookup_connection_value(conn, MHD_GET_ARGUMENT_KIND, "len");
    if (name && len_s) {
        char buf[BUFSIZE];
        long l = strtol(len_s, NULL, 0);
        if (l < 0 || l > 400) return MHD_NO;
        memcpy(buf, name, (size_t)l);
    }
    FILE *fp = fopen("index.html", "rb");
    if (!fp) {
        const char *err = "<html><body>404 not found</body></html>";
        struct MHD_Response *resp = MHD_create_response_from_buffer(
            strlen(err), (void*)err, MHD_RESPMEM_PERSISTENT);
        int ret = MHD_queue_response(conn, MHD_HTTP_NOT_FOUND, resp);
        MHD_destroy_response(resp);
        return ret;
    }
    if (fseek(fp, 0, SEEK_END) != 0) { fclose(fp); return MHD_NO; }
    long size = ftell(fp);
    if (size < 0) { fclose(fp); return MHD_NO; }
    fseek(fp, 0, SEEK_SET);

    char *page = malloc(size ? (size_t)size : 1);
    if (!page) { fclose(fp); return MHD_NO; }

    size_t n = fread(page, 1, (size_t)size, fp);
    fclose(fp);
    struct MHD_Response *resp = MHD_create_response_from_buffer(
        n, (void*)page, MHD_RESPMEM_MUST_FREE);
    if (!resp) {
        free(page);
        return MHD_NO;
    }

    MHD_add_response_header(resp, "Content-Type", "text/html; charset=utf-8");
    int ret = MHD_queue_response(conn, MHD_HTTP_OK, resp);
    MHD_destroy_response(resp);
    return ret;
}

int main() {
    struct MHD_Daemon *d = MHD_start_daemon(MHD_USE_THREAD_PER_CONNECTION, PORT, NULL, NULL, &response, NULL, MHD_OPTION_END);
    if (!d) return 1;
    getchar();
    MHD_stop_daemon(d);
    return 0;
}