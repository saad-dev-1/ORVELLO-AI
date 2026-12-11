<?php

use App\Http\Middleware\EnsureDashboardToken;
use Illuminate\Foundation\Application;
use Illuminate\Foundation\Configuration\Exceptions;
use Illuminate\Foundation\Configuration\Middleware;
use Illuminate\Http\Request;

$app = Application::configure(basePath: dirname(__DIR__))
    ->withRouting(
        web: __DIR__.'/../routes/web.php',
        api: __DIR__.'/../routes/api.php',
        commands: __DIR__.'/../routes/console.php',
        health: '/up',
    )
    ->withMiddleware(function (Middleware $middleware): void {
        // Vercel's edge terminates HTTPS and sets X-Forwarded-* itself, so trust it there.
        if (getenv('VERCEL')) {
            $middleware->trustProxies(at: '*');
        }

        $middleware->alias([
            'dashboard.token' => EnsureDashboardToken::class,
        ]);
    })
    ->withExceptions(function (Exceptions $exceptions): void {
        // Always answer API routes with JSON, even if the client forgot the Accept header.
        $exceptions->shouldRenderJsonWhen(
            fn (Request $request) => $request->is('api/*') || $request->expectsJson(),
        );
    })->create();

// On Vercel only /tmp is writable, so keep compiled views, cache, logs and recordings there.
if (getenv('VERCEL')) {
    $storage = '/tmp/storage';
    foreach (['app/private', 'app/public', 'framework/cache/data', 'framework/views', 'logs'] as $dir) {
        if (! is_dir("$storage/$dir")) {
            mkdir("$storage/$dir", 0755, true);
        }
    }
    $app->useStoragePath($storage);
}

return $app;
