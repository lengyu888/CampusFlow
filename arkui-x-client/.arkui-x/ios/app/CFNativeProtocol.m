#import "CFNativeProtocol.h"
#import <CoreFoundation/CoreFoundation.h>

BOOL CFNativeIdentifier(id value, NSUInteger maximum) {
    if (![value isKindOfClass:NSString.class] || [value length] == 0 || [value length] > maximum) return NO;
    NSCharacterSet *allowed = [NSCharacterSet characterSetWithCharactersInString:
        @"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._-"];
    return [value rangeOfCharacterFromSet:allowed.invertedSet].location == NSNotFound;
}

static BOOL CFNativeNumber(id value) {
    return [value isKindOfClass:NSNumber.class] &&
        CFGetTypeID((__bridge CFTypeRef)value) != CFBooleanGetTypeID();
}

NSDictionary *CFNativeCommand(NSString *json) {
    if (![json isKindOfClass:NSString.class] || json.length > 100000) return nil;
    NSData *data = [json dataUsingEncoding:NSUTF8StringEncoding];
    if (!data) return nil;
    id command = [NSJSONSerialization JSONObjectWithData:data options:0 error:nil];
    if (![command isKindOfClass:NSDictionary.class] || !CFNativeNumber(command[@"v"]) ||
        [command[@"v"] doubleValue] != 1 || !CFNativeIdentifier(command[@"request_id"], 128)) return nil;
    NSString *op = command[@"op"];
    NSSet *ops = [NSSet setWithArray:@[@"capabilities", @"recognition.start", @"recognition.finish",
        @"recognition.cancel", @"speech.start", @"speech.stop", @"voice.dispose", @"clock.sample"]];
    if (![op isKindOfClass:NSString.class] || ![ops containsObject:op]) return nil;
    if ([op isEqualToString:@"clock.sample"] && [command count] != 3) return nil;
    if ([op hasPrefix:@"recognition."] || [op isEqualToString:@"speech.start"]) {
        if (!CFNativeIdentifier(command[@"operation_id"], 128)) return nil;
    } else if (command[@"operation_id"] && !CFNativeIdentifier(command[@"operation_id"], 128)) return nil;
    if ([op isEqualToString:@"speech.start"]) {
        id text = command[@"text"];
        if (![text isKindOfClass:NSString.class] || [text length] > 32000 ||
            [[text stringByTrimmingCharactersInSet:NSCharacterSet.whitespaceAndNewlineCharacterSet] length] == 0) return nil;
    }
    return command;
}
