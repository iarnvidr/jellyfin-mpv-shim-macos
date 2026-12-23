#import "../../work/WindowPlacement.h"
#include <assert.h>

void JellyfinInstallNativeMenus(void) {}
void JellyfinClosePlayerWindow(void) {}

// Keep the window offscreen. Simulate visibility only for the native
// notification handlers, without ordering anything onto the desktop.
@interface PlacementWindow : NSWindow
@property BOOL simulatedVisible;
@end
@implementation PlacementWindow
- (BOOL)canBecomeMainWindow { return YES; }
- (BOOL)isVisible { return self.simulatedVisible; }
@end

static PlacementWindow *makeWindow(void) {
    PlacementWindow *window = [[PlacementWindow alloc]
        initWithContentRect:NSMakeRect(0, 0, 600, 400)
                  styleMask:NSWindowStyleMaskTitled | NSWindowStyleMaskResizable |
                            NSWindowStyleMaskFullSizeContentView
                    backing:NSBackingStoreBuffered defer:NO];
    window.simulatedVisible = YES;
    [NSNotificationCenter.defaultCenter postNotificationName:NSWindowDidBecomeKeyNotification object:window];
    return window;
}

static void checkRelaunch(void) {
    [NSApplication.sharedApplication setActivationPolicy:NSApplicationActivationPolicyProhibited];
    NSNotificationCenter *center = NSNotificationCenter.defaultCenter;
    PlacementWindow *first = makeWindow();
    NSRect bounds = first.screen.visibleFrame;
    assert(fabs(NSMidX(first.frame) - NSMidX(bounds)) <= 1);
    assert(fabs(NSMidY(first.frame) - NSMidY(bounds)) <= 1);
    [first setFrame:NSOffsetRect(bounds, 100, -90) display:NO];
    [center postNotificationName:NSWindowDidResizeNotification object:first];
    [NSRunLoop.currentRunLoop runUntilDate:[NSDate dateWithTimeIntervalSinceNow:.05]];
    assert(NSEqualRects(first.frame, bounds));
    [first setFrame:NSMakeRect(NSMinX(bounds)+52, NSMinY(bounds)+37, 640, 380) display:NO];
    NSRect moved = first.frame;
    [center postNotificationName:NSWindowDidBecomeKeyNotification object:first];
    assert(NSEqualRects(first.frame, moved));
    [center postNotificationName:NSWindowDidMoveNotification object:first];
    [center postNotificationName:NSWindowWillEnterFullScreenNotification object:first];
    [first setFrame:bounds display:NO];
    [center postNotificationName:NSWindowDidResizeNotification object:first];
    first.simulatedVisible = NO;
    PlacementWindow *next = makeWindow();
    if ([NSProcessInfo.processInfo.environment[@"JELLYFIN_PLAYER_REMEMBER_WINDOW"] boolValue]) {
        assert(NSEqualRects(next.frame, moved));
        // A second layout can displace an otherwise completely visible window.
        [next setFrame:NSOffsetRect(moved, 0, 117) display:NO];
        [center postNotificationName:NSWindowDidMoveNotification object:next];
        [NSRunLoop.currentRunLoop runUntilDate:[NSDate dateWithTimeIntervalSinceNow:.05]];
        assert(NSEqualRects(next.frame, moved));
        [center postNotificationName:NSWindowWillMoveNotification object:next];
        NSRect dragged = NSOffsetRect(moved, 20, 10);
        [next setFrame:dragged display:NO];
        [center postNotificationName:NSWindowDidMoveNotification object:next];
        [NSRunLoop.currentRunLoop runUntilDate:[NSDate dateWithTimeIntervalSinceNow:1.05]];
        assert(NSEqualRects(next.frame, dragged));
    } else {
        assert(fabs(NSMidX(next.frame) - NSMidX(bounds)) <= 1);
        assert(fabs(NSMidY(next.frame) - NSMidY(bounds)) <= 1);
    }
    next.simulatedVisible = NO;
}

int main(void) {
    @autoreleasepool {
        checkRelaunch();
        NSRect desktop = NSMakeRect(0, 0, 1512, 948);
        NSSize minimum = NSMakeSize(480, 300);
        NSSize pixels = NSMakeSize(3024, 1896);
        // Legacy settings only know the Retina pixel size. A full desktop
        // window previously opened at (516, -339) on this display.
        assert(NSEqualRects(openingFrame(pixels, minimum, desktop, nil, NO), desktop));
        NSRect normal = NSMakeRect(73, 198, 1040, 640);
        NSDictionary *record = windowPlacement(normal, desktop, @"built-in");
        assert(NSEqualRects(openingFrame(pixels, minimum, desktop, record, YES), normal));
        NSRect moved = NSMakeRect(-1920, 35, 1920, 1040);
        assert(NSEqualRects(openingFrame(pixels, minimum, moved, record, YES),
                            NSMakeRect(-1847, 325, 1040, 640)));
        assert(NSEqualRects(openingFrame(pixels, minimum, moved, record, NO),
                            NSMakeRect(-1480, 235, 1040, 640)));
        NSRect small = NSMakeRect(-800, -500, 800, 480);
        assert(NSEqualRects(openingFrame(pixels, minimum, small, record, YES), small));
        NSDictionary *outside = windowPlacement(NSMakeRect(1200, -50, 900, 600), desktop, @"A");
        assert(NSEqualRects(openingFrame(pixels, minimum, desktop, outside, YES),
                            NSMakeRect(612, 0, 900, 600)));
        for (id malformed in @[@{}, @42, @{@"display": @"A", @"width": @"no"},
                               windowPlacement(NSMakeRect(0, NAN, 800, 450), desktop, @"A")]) {
            assert(NSEqualRects(openingFrame(NSMakeSize(200, 150), minimum, desktop, malformed, YES),
                                NSMakeRect(516, 324, 480, 300)));
        }
    }
    return 0;
}
