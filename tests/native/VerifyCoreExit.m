// Link the production constructor to a windowless helper. Losing this test
// parent must also end its child, even though no quit command was sent.
#import <Foundation/Foundation.h>
#import <unistd.h>

void JellyfinInstallNativeMenus(void) {}
void JellyfinClosePlayerWindow(void) {}

int main(int argc, const char *argv[]) {
    @autoreleasepool {
        if (argc > 1) {
            // The parent waits for this byte before it exits.
            write(STDOUT_FILENO, "R", 1);
            sleep(5);
            write(STDERR_FILENO, "orphan survived\n", 16);
            return 1;
        }
        NSTask *child = [NSTask new];
        child.executableURL = [NSURL fileURLWithPath:@(argv[0])];
        child.arguments = @[@"child"];
        child.environment = @{@"JELLYFIN_PLAYER_HOSTED": @"1",
                              @"JELLYFIN_PLAYER_CORE_PID": @(getpid()).stringValue};
        NSPipe *ready = [NSPipe pipe];
        child.standardOutput = ready;
        if (![child launchAndReturnError:nil]) return 2;
        NSData *signal = [ready.fileHandleForReading readDataOfLength:1];
        if (signal.length != 1 || !child.running) return 3;
        printf("%d\n", child.processIdentifier);
        fflush(stdout);
        // Keep the child alive long enough to finish registering its source.
        usleep(100000);
        return 0;
    }
}
