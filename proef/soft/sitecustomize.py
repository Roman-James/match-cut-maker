# Alleen voor de proef: de Macs bij GitHub hebben geen videokaart, dus OpenGL uit software.
import sys
def patch():
    import glfw, objc, AppKit
    make, keep = glfw.create_window, {}
    def create(*a):
        glfw.window_hint(glfw.CLIENT_API, glfw.NO_API); w = make(*a)
        f = AppKit.NSOpenGLPixelFormat.alloc().initWithAttributes_([99, 0x4100, 8, 24, 11, 8, 70, 0x00020400, 0])
        c = AppKit.NSOpenGLContext.alloc().initWithFormat_shareContext_(f, None); p = glfw.get_cocoa_window(w)
        c.setView_(objc.objc_object(c_void_p=p).contentView()); keep["c"] = c; print("software-OpenGL", f is not None, c is not None, file=sys.stderr, flush=True); return w
    glfw.create_window = create; glfw.make_context_current = lambda w: keep["c"].makeCurrentContext(); glfw.swap_buffers = lambda w: keep["c"].flushBuffer(); glfw.swap_interval = lambda n: None
class F:
    def find_spec(self, name, path=None, target=None):
        if name == "matchcut.engine":
            sys.meta_path.remove(self); patch()
sys.meta_path.insert(0, F())
