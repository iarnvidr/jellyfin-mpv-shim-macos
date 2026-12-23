#pragma once
#import <Cocoa/Cocoa.h>

static NSRect fitFrame(NSRect frame, NSRect bounds) {
    frame.size.width = MIN(frame.size.width, bounds.size.width);
    frame.size.height = MIN(frame.size.height, bounds.size.height);
    frame.origin.x = MAX(NSMinX(bounds), MIN(frame.origin.x, NSMaxX(bounds)-frame.size.width));
    frame.origin.y = MAX(NSMinY(bounds), MIN(frame.origin.y, NSMaxY(bounds)-frame.size.height));
    return frame;
}

// AppKit points, relative to the usable top left of this display. Global
// coordinates change when the user rearranges screens or moves the Dock.
static NSDictionary *windowPlacement(NSRect frame, NSRect bounds, NSString *display) {
    return @{@"display": display, @"left": @(NSMinX(frame) - NSMinX(bounds)),
             @"top": @(NSMaxY(bounds) - NSMaxY(frame)),
             @"width": @(frame.size.width), @"height": @(frame.size.height)};
}

static BOOL validPlacement(NSDictionary *saved) {
    if (![saved isKindOfClass:NSDictionary.class] ||
        ![saved[@"display"] isKindOfClass:NSString.class]) return NO;
    for (NSString *key in @[@"left", @"top", @"width", @"height"]) {
        NSNumber *number = saved[key];
        if (![number isKindOfClass:NSNumber.class] || !isfinite(number.doubleValue) ||
            fabs(number.doubleValue) > 100000) return NO;
    }
    return [saved[@"width"] doubleValue] > 0 && [saved[@"height"] doubleValue] > 0;
}

static NSRect openingFrame(NSSize initial, NSSize minimum, NSRect bounds,
                           NSDictionary *saved, BOOL sameDisplay) {
    if (validPlacement(saved)) {
        initial = NSMakeSize([saved[@"width"] doubleValue], [saved[@"height"] doubleValue]);
    } else {
        sameDisplay = NO;
    }
    CGFloat width = MIN(bounds.size.width, MAX(minimum.width, initial.width));
    CGFloat height = MIN(bounds.size.height, MAX(minimum.height, initial.height));
    CGFloat left = sameDisplay ? [saved[@"left"] doubleValue] : (bounds.size.width - width) / 2;
    CGFloat top = sameDisplay ? [saved[@"top"] doubleValue] : (bounds.size.height - height) / 2;
    return fitFrame(NSMakeRect(NSMinX(bounds) + left, NSMaxY(bounds) - top - height,
                               width, height), bounds);
}
