<?php

// Vercel entry point: every request is forwarded to Laravel's front controller.
// The function lives in /api, so present it as /index.php; otherwise Laravel
// treats "/api" as the base path and strips it from every route.
$_SERVER['SCRIPT_NAME'] = '/index.php';
$_SERVER['PHP_SELF'] = '/index.php';
$_SERVER['SCRIPT_FILENAME'] = __DIR__.'/../public/index.php';

require __DIR__.'/../public/index.php';
