// SPDX-License-Identifier: GPL-3.0-or-later
/* Plain, single-line task metrics only. GTK retains selection, clipping,
 * accessibility, background painting, sizing and theme handling. */
#define Py_LIMITED_API 0x030A0000
#include <Python.h>
#include <gtk/gtk.h>

#define SLOTS 8
typedef struct {
    PangoLayout *layout;
    int width, height;
} Measure;

typedef struct {
    GtkCellRendererText parent;
    Measure slots[SLOTS];
    guint next, serial;
} TaskMeterText;
typedef GtkCellRendererTextClass TaskMeterTextClass;
G_DEFINE_TYPE(TaskMeterText, taskmtr_text, GTK_TYPE_CELL_RENDERER_TEXT)

static void reset(TaskMeterText *self) {
    for (int i=0; i<SLOTS; ++i)
        g_clear_object(&self->slots[i].layout);
    self->next=0;
}

static void dispose(GObject *obj) {
    reset((TaskMeterText *)obj);
    G_OBJECT_CLASS(taskmtr_text_parent_class)->dispose(obj);
}

static void render(GtkCellRenderer *cell, cairo_t *cr, GtkWidget *widget,
                   const GdkRectangle *bg, const GdkRectangle *area,
                   GtkCellRendererState flags) {
    TaskMeterText *self=(TaskMeterText *)cell;
    if (flags || gtk_widget_get_direction(widget)!=GTK_TEXT_DIR_LTR)
        goto standard;
    char *text=NULL;
    g_object_get(cell,"text",&text,NULL);
    if (!text || !*text) { g_free(text); return; }
    PangoContext *ctx=gtk_widget_get_pango_context(widget);
    guint serial=pango_context_get_serial(ctx);
    if (serial!=self->serial ||
        (self->slots[0].layout && pango_layout_get_context(self->slots[0].layout)!=ctx)) {
        reset(self);
        self->serial=serial;
    }
    Measure *m=NULL;
    for (int i=0; i<SLOTS; ++i) {
        Measure *entry=&self->slots[i];
        if (entry->layout && !strcmp(pango_layout_get_text(entry->layout),text)) {
            m=entry;
            break;
        }
    }
    if (!m) {
        m=&self->slots[self->next++ % SLOTS];
        if (!m->layout) m->layout=gtk_widget_create_pango_layout(widget,text);
        else pango_layout_set_text(m->layout,text,-1);
        pango_layout_get_pixel_size(m->layout,&m->width,&m->height);
    }
    g_free(text);
    int px,py;
    float ax,ay;
    gtk_cell_renderer_get_padding(cell,&px,&py);
    gtk_cell_renderer_get_alignment(cell,&ax,&ay);
    int dx=area->width-2*px-m->width, dy=area->height-2*py-m->height;
    if (dx<0 || dy<0) goto standard;
    gtk_render_layout(gtk_widget_get_style_context(widget),cr,
        area->x+px+(int)(ax*dx),area->y+py+(int)(ay*dy),m->layout);
    return;
standard:
    GTK_CELL_RENDERER_CLASS(taskmtr_text_parent_class)->render(cell,cr,widget,bg,area,flags);
}

static void taskmtr_text_init(TaskMeterText *self) { (void)self; }
static void taskmtr_text_class_init(TaskMeterTextClass *cls) {
    G_OBJECT_CLASS(cls)->dispose=dispose;
    GTK_CELL_RENDERER_CLASS(cls)->render=render;
}

static struct PyModuleDef module={PyModuleDef_HEAD_INIT,"_taskmtr_gtk",NULL,-1,NULL};
PyMODINIT_FUNC PyInit__taskmtr_gtk(void) {
    g_type_ensure(taskmtr_text_get_type());
    return PyModule_Create(&module);
}
