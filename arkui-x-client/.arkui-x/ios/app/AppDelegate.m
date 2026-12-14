/*
 * Copyright (c) 2023 Huawei Device Co., Ltd.
 * Licensed under the Apache License, Version 2.0 (the "License");
 * you may not use this file except in compliance with the License.
 * You may obtain a copy of the License at
 *
 *     http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 */

#import "AppDelegate.h"
#import <UserNotifications/UserNotifications.h>
#import "EntryEntryAbilityViewController.h"
#import <libarkui_ios/StageApplication.h>
#import <libarkui_ios/UINavigationController+StatusBar.h>

#define BUNDLE_DIRECTORY @"arkui-x"
#define BUNDLE_NAME @"com.campusflow.agent"

@interface AppDelegate ()

@end

@implementation AppDelegate

// Only remove IDs journaled by the previous version. No authorization or scheduling.
- (void)retireLegacyTaskNotifications {
    NSURL *support = [NSFileManager.defaultManager URLsForDirectory:NSApplicationSupportDirectory
        inDomains:NSUserDomainMask].firstObject;
    NSURL *file = [support URLByAppendingPathComponent:@"CampusFlow/reminders-v1.plist"];
    if (!file || ![NSFileManager.defaultManager fileExistsAtPath:file.path]) return;
    NSData *data = [NSData dataWithContentsOfURL:file];
    if (!data) return;
    id ledger = [NSPropertyListSerialization propertyListWithData:data options:0 format:nil error:nil];
    if (![ledger isKindOfClass:NSDictionary.class]) return;
    NSDictionary *items = ledger[@"items"];
    if (![items isKindOfClass:NSDictionary.class]) return;
    for (NSString *key in items) {
        if (![key isKindOfClass:NSString.class] || ![key hasPrefix:@"campusflow."]) return;
    }
    if (items.count > 0) {
        UNUserNotificationCenter *center = UNUserNotificationCenter.currentNotificationCenter;
        [center removePendingNotificationRequestsWithIdentifiers:items.allKeys];
        [center removeDeliveredNotificationsWithIdentifiers:items.allKeys];
        // Removal is asynchronous. Keep the journal for another launch if still pending.
        [center getPendingNotificationRequestsWithCompletionHandler:^(NSArray<UNNotificationRequest *> *requests) {
            for (UNNotificationRequest *request in requests) {
                if (items[request.identifier]) return;
            }
            [NSFileManager.defaultManager removeItemAtURL:file error:nil];
        }];
    } else {
        [NSFileManager.defaultManager removeItemAtURL:file error:nil];
    }
}

- (BOOL)application:(UIApplication *)application didFinishLaunchingWithOptions:(NSDictionary *)launchOptions {
    [self retireLegacyTaskNotifications];
    [StageApplication configModuleWithBundleDirectory:BUNDLE_DIRECTORY];
    [StageApplication launchApplication];

    NSString *instanceName = [NSString stringWithFormat:@"%@:%@:%@",BUNDLE_NAME, @"entry", @"EntryAbility"];
    EntryEntryAbilityViewController *mainView = [[EntryEntryAbilityViewController alloc] initWithInstanceName:instanceName];
    [self setNavRootVC:mainView];
    return YES;
}

- (BOOL)application:(UIApplication *)app openURL:(NSURL *)url options:(NSDictionary<NSString *,id> *)options {

    NSString *bundleName = url.scheme;
    NSString *moduleName = url.host;
    NSString *abilityName, *params;

    NSURLComponents * urlComponents = [NSURLComponents componentsWithString:url.absoluteString];
    NSArray <NSURLQueryItem *> *array = urlComponents.queryItems;
    for (NSURLQueryItem * item in array) {
        if ([item.name isEqualToString:@"abilityName"]) {
            abilityName = item.value;
        } else if ([item.name isEqualToString:@"params"]) {
            params = item.value;
        }
    }

    [self handleOpenUrlWithBundleName:bundleName
                           moduleName:moduleName
                          abilityName:abilityName
                               params:params, nil];

    return YES;
}

- (BOOL)handleOpenUrlWithBundleName:(NSString *)bundleName
                         moduleName:(NSString *)moduleName
                        abilityName:(NSString *)abilityName
                             params:(NSString *)params, ...NS_REQUIRES_NIL_TERMINATION {

    id rootVC = [[UIApplication sharedApplication].delegate window].rootViewController;
    BOOL hasRoot = NO;
    if ([rootVC isKindOfClass:[UINavigationController class]]) {
        hasRoot = YES;
    }

    id subStageVC = nil;

    if ([moduleName isEqualToString:@"entry"] && [abilityName isEqualToString:@"EntryAbility"]) {
        NSString *instanceName = [NSString stringWithFormat:@"%@:%@:%@",bundleName, moduleName, abilityName];
        EntryEntryAbilityViewController *entryOtherVC = [[EntryEntryAbilityViewController alloc] initWithInstanceName:instanceName];
        entryOtherVC.params = params;
        subStageVC = (EntryEntryAbilityViewController *)entryOtherVC;
    } // other ViewController

    if (!subStageVC) {
        return NO;
    }

    if (!hasRoot) {
        [self setNavRootVC:subStageVC];
    } else {
        UINavigationController *rootNav = (UINavigationController *)self.window.rootViewController;
        [rootNav pushViewController:subStageVC animated:YES];
    }
    return YES;
}

- (void)setNavRootVC:(id)viewController {
    self.window = [[UIWindow alloc] initWithFrame:[UIScreen mainScreen].bounds];
    self.window.backgroundColor = [UIColor colorWithRed:246.0/255.0 green:244.0/255.0 blue:239.0/255.0 alpha:1.0];
    [self.window makeKeyAndVisible];
    UINavigationController *navi = [[UINavigationController alloc]initWithRootViewController:viewController];
    [self setNaviAppearance:navi];
    self.window.rootViewController = navi;
}

- (void)setNaviAppearance:(UINavigationController *)navi {
    if (@available(iOS 13.0, *)) {
        UINavigationBarAppearance *appearance = [UINavigationBarAppearance new];
        [appearance configureWithOpaqueBackground];
        appearance.backgroundColor = [UIColor colorWithRed:246.0/255.0 green:244.0/255.0 blue:239.0/255.0 alpha:1.0];
        navi.navigationBar.standardAppearance = appearance;
        navi.navigationBar.scrollEdgeAppearance = appearance;
    } else {
        navi.navigationBar.barTintColor = [UIColor colorWithRed:246.0/255.0 green:244.0/255.0 blue:239.0/255.0 alpha:1.0];
        navi.navigationBar.translucent = NO;
    }
}

@end
