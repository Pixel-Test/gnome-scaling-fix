/*
 * SPDX-License-Identifier: GPL-2.0-or-later
 *
 * Minimal X11 client that reports what a game would see:
 *   screen WxH      size of the X11 screen
 *   fullscreen WxH  size of a borderless fullscreen window
 *   window WxH      size of a normal window after creating it
 *   settled WxH     size after repeatedly asking for the size it already has
 */
#include <X11/Xatom.h>
#include <X11/Xlib.h>
#include <X11/Xutil.h>
#include <poll.h>
#include <stdio.h>
#include <stdlib.h>

static void
settle (Display *dpy, int ms)
{
  struct pollfd fd = { .fd = ConnectionNumber (dpy), .events = POLLIN };

  XFlush (dpy);
  do
    {
      while (XPending (dpy))
        {
          XEvent event;
          XNextEvent (dpy, &event);
        }
    }
  while (poll (&fd, 1, ms) > 0);
}

static void
get_size (Display *dpy, Window window, int *width, int *height)
{
  XWindowAttributes attributes;

  XGetWindowAttributes (dpy, window, &attributes);
  *width = attributes.width;
  *height = attributes.height;
}

static Window
create_window (Display *dpy, int width, int height)
{
  Window window = XCreateSimpleWindow (dpy, DefaultRootWindow (dpy), 0, 0,
                                       width, height, 0, 0, 0xff0000);

  XSelectInput (dpy, window, StructureNotifyMask);
  return window;
}

int
main (void)
{
  Display *dpy = XOpenDisplay (NULL);
  Window window;
  Atom state, fullscreen;
  int width, height, i;

  if (!dpy)
    {
      fprintf (stderr, "cannot open display\n");
      return EXIT_FAILURE;
    }

  settle (dpy, 500);
  printf ("screen %dx%d\n",
          DisplayWidth (dpy, DefaultScreen (dpy)),
          DisplayHeight (dpy, DefaultScreen (dpy)));

  state = XInternAtom (dpy, "_NET_WM_STATE", False);
  fullscreen = XInternAtom (dpy, "_NET_WM_STATE_FULLSCREEN", False);
  window = create_window (dpy, 800, 600);
  XChangeProperty (dpy, window, state, XA_ATOM, 32, PropModeReplace,
                   (unsigned char *) &fullscreen, 1);
  XMapWindow (dpy, window);
  settle (dpy, 700);
  get_size (dpy, window, &width, &height);
  printf ("fullscreen %dx%d\n", width, height);
  XDestroyWindow (dpy, window);

  window = create_window (dpy, 1001, 703);
  XMapWindow (dpy, window);
  settle (dpy, 700);
  get_size (dpy, window, &width, &height);
  printf ("window %dx%d\n", width, height);

  for (i = 0; i < 20; i++)
    {
      XResizeWindow (dpy, window, width, height);
      settle (dpy, 40);
      get_size (dpy, window, &width, &height);
    }
  printf ("settled %dx%d\n", width, height);

  XCloseDisplay (dpy);
  return EXIT_SUCCESS;
}
