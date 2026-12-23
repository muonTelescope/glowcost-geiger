/* The control loop's own code against the supply model of logic_test.c, printed for a chart: milliseconds, volts, on-time in us, for a weak, typical and strong board.
 * Tube current 1 uA, then 20 uA from 3 s to 4 s.   make trace */
#define main tests_main
#include "logic_test.c"
#undef main
int main(void) {
    const char *name[] = { "weakest", "typical", "strongest" };
    puts("board,ms,volts,ontime_us");
    for (int b = 0; b < 3; b++) {
        struct hv h; struct sim m = { 0, 0, (double[]){ .67, 1, 2 }[b], 1e-6, 3.3, 1.2, 0, 0 }; hv_init(&h); hv_request(&h, true);
        for (int t = 0; t < 5000; t += 5) { m.tube = t >= 3000 && t < 4000 ? 20e-6 : 1e-6; run(&h, &m, 5, 0); printf("%s,%d,%.1f,%.2f\n", name[b], t + 5, m.v, h.ontime / 48.0); }
    }
    return fails != 0;
}
