/* Harmless known-answer test DLL. It reads no files and has no side effects. */
__declspec(dllexport) int fixture_add(int a,int b) { return a+b; }
