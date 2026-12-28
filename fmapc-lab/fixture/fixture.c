/* Known-answer EXE for native Windows DLL loading; no desktop automation. */
#include <stdio.h>
__declspec(dllimport) int fixture_add(int a,int b);
int main(void) {
    const int result=fixture_add(19,23);
    if(result!=42) { fputs("fixture mismatch\n",stderr); return 2; }
    puts("FMAPC_FIXTURE_EXE_OK:42");
    puts("FMAPC_FIXTURE_PLUGIN_OK:42");
    return 0;
}
