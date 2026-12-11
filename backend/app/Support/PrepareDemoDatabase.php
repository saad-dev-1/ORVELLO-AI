<?php

namespace App\Support;

use App\Models\Order;
use Database\Seeders\DemoSeeder;
use Illuminate\Support\Facades\Artisan;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Log;
use Throwable;

/**
 * Keeps the hosted demo ready without a release step.
 *
 * Vercel cannot run `php artisan migrate` on deploy, and its database
 * secrets cannot be pulled to a laptop. So on the first request a fresh
 * instance serves, this runs pending migrations, seeds the catalog and the
 * demo month when the database is empty, and refreshes the demo once it is a
 * day old, so the dashboard always looks current.
 *
 * Cost per request: one file check in /tmp. The database is only touched
 * when the flag is missing or more than an hour old.
 */
class PrepareDemoDatabase
{
    private const LOCK_ID = 774_201;

    public static function run(): void
    {
        $files = glob(database_path('migrations/*.php')) ?: [];
        $flag = sys_get_temp_dir().'/orvello-ready-'.md5(implode('|', array_map('basename', $files)));

        if (is_file($flag) && filemtime($flag) > time() - 3600) {
            return;
        }

        try {
            self::locked(function () {
                Artisan::call('migrate', ['--force' => true]);

                $newestDemo = Order::query()->where('source', DemoSeeder::SOURCE)->max('created_at');

                if (Order::query()->doesntExist()) {
                    Artisan::call('db:seed', ['--force' => true]);
                } elseif ($newestDemo === null || now()->parse($newestDemo)->lt(now()->subDay())) {
                    Artisan::call('demo:reset', ['--force' => true]);
                }
            });
            @touch($flag);
        } catch (Throwable $e) {
            // The request still runs; the next one tries again.
            Log::error('Preparing the demo database failed: '.$e->getMessage());
        }
    }

    /** One instance at a time: a Postgres advisory lock, held for this connection only. */
    private static function locked(callable $work): void
    {
        $pgsql = DB::connection()->getDriverName() === 'pgsql';

        if ($pgsql) {
            DB::select('select pg_advisory_lock(?)', [self::LOCK_ID]);
        }

        try {
            $work();
        } finally {
            if ($pgsql) {
                DB::select('select pg_advisory_unlock(?)', [self::LOCK_ID]);
            }
        }
    }
}
