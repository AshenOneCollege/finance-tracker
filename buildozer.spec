[app]
title = Lloyds finance tracker
package.name = financetracker
package.domain = org.personal
source.dir = .
source.include_exts = py,png,jpg,kv,json,txt,ttf
# Tests, docs and build output don't need to be inside the app
source.exclude_dirs = tests, docs, bin, .buildozer, .github
version = 1.0
# sqlite3 has to be listed on Android, or Python's database module is missing
requirements = python3,kivy,sqlite3
orientation = portrait, landscape
fullscreen = 0
android.archs = arm64-v8a
android.api = 35
android.minapi = 26
android.accept_sdk_license = True

[buildozer]
log_level = 2
