#pragma once
/* Highlight-Desk Cam: GCC/mingw Ersatz fuer libobs threading-windows.h */
#include <stdbool.h>
static inline long os_atomic_inc_long(volatile long *v) { return __atomic_add_fetch(v, 1, __ATOMIC_SEQ_CST); }
static inline long os_atomic_dec_long(volatile long *v) { return __atomic_sub_fetch(v, 1, __ATOMIC_SEQ_CST); }
static inline long os_atomic_load_long(const volatile long *v) { return __atomic_load_n(v, __ATOMIC_SEQ_CST); }
static inline void os_atomic_set_bool(volatile bool *p, bool v) { __atomic_store_n(p, v, __ATOMIC_SEQ_CST); }
static inline bool os_atomic_load_bool(const volatile bool *p) { return __atomic_load_n(p, __ATOMIC_SEQ_CST); }
