// SPDX-License-Identifier: GPL-3.0-or-later
/* Stable CPython ABI. No Python object is touched while the GIL is released. */
#define PY_SSIZE_T_CLEAN
#define Py_LIMITED_API 0x030A0000
#include <Python.h>
#include <stdint.h>

extern size_t taskmtr_scan_v1(const unsigned char *, size_t, size_t,
                            unsigned char *, size_t);

static PyObject *scan(PyObject *self, PyObject *args) {
    const char *src;
    Py_ssize_t len, count;
    if (!PyArg_ParseTuple(args, "y#n", &src, &len, &count))
        return NULL;
    if (len % 4 || count < 0 || count > len / 4 || count > (PY_SSIZE_T_MAX - 4096) / 128) {
        PyErr_SetString(PyExc_ValueError, "Invalid PID buffer");
        return NULL;
    }
    size_t cap = 4096 + 128 * count;
    for (int attempt = 0; attempt < 3; ++attempt) {
        unsigned char *out = PyMem_Malloc(cap);
        if (!out) return PyErr_NoMemory();
        size_t size;
        Py_BEGIN_ALLOW_THREADS
        size = taskmtr_scan_v1((const unsigned char *)src, len, count, out, cap);
        Py_END_ALLOW_THREADS
        if (size && size <= cap) {
            PyObject *result = PyBytes_FromStringAndSize((const char *)out, size);
            PyMem_Free(out);
            return result;
        }
        PyMem_Free(out);
        if (!size || size > PY_SSIZE_T_MAX - 4096) break;
        cap = size + 4096;
    }
    PyErr_SetString(PyExc_ValueError, "Native process scan failed");
    return NULL;
}

static PyMethodDef methods[] = {
    {"scan_v1", scan, METH_VARARGS, "Read Linux task counters."},
    {NULL, NULL, 0, NULL}
};
static struct PyModuleDef module = {
    PyModuleDef_HEAD_INIT, "_taskmtr", NULL, -1, methods
};
PyMODINIT_FUNC PyInit__taskmtr(void) { return PyModule_Create(&module); }
