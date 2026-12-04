<?php
declare(strict_types=1);

/**
 * Custom Tour Request Form - Configuration
 *
 * 管理者メールアドレスや送信元設定は、以下のいずれかで簡単に変更できます：
 *  1. 同じフォルダに `.env` ファイルを配置する（推奨・Git管理外）
 *  2. 下記 $defaults 配列の値を直接編集する
 */

if (!function_exists('ctr_load_env')) {
    /**
     * Load simple KEY=VALUE pairs from .env file if present.
     *
     * @param string $envPath
     * @return array<string, string>
     */
    function ctr_load_env(string $envPath): array
    {
        $values = [];
        if (!is_file($envPath) || !is_readable($envPath)) {
            return $values;
        }

        $lines = file($envPath, FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES);
        if ($lines === false) {
            return $values;
        }

        foreach ($lines as $line) {
            $trimmed = trim($line);
            if ($trimmed === '' || substr($trimmed, 0, 1) === '#') {
                continue;
            }
            $pos = strpos($trimmed, '=');
            if ($pos === false) {
                continue;
            }
            $key = trim(substr($trimmed, 0, $pos));
            $val = trim(substr($trimmed, $pos + 1));

            // Strip matching surrounding quotes
            if (
                strlen($val) >= 2 &&
                (($val[0] === '"' && $val[strlen($val) - 1] === '"') ||
                 ($val[0] === "'" && $val[strlen($val) - 1] === "'"))
            ) {
                $val = substr($val, 1, -1);
            }
            if ($key !== '') {
                $values[$key] = $val;
            }
        }
        return $values;
    }
}

$envValues = ctr_load_env(__DIR__ . '/.env');

$getSetting = static function (string $key, string $default) use ($envValues): string {
    if (isset($envValues[$key]) && $envValues[$key] !== '') {
        return $envValues[$key];
    }
    $sysVal = getenv($key);
    if ($sysVal !== false && $sysVal !== '') {
        return $sysVal;
    }
    return $default;
};

return [
    // 管理者通知先メールアドレス（後で .env またはここで差し替え可能）
    'admin_email'       => $getSetting('ADMIN_EMAIL', 't1738315@gmail.com'),

    // 送信元メールアドレス（ConoHa WINGのドメインに合わせるとスパム判定されにくい）
    'mail_from_address' => $getSetting('MAIL_FROM_ADDRESS', 'noreply@2026091711175w334chu.conohawing.com'),
    'mail_from_name'    => $getSetting('MAIL_FROM_NAME', 'Japan Custom Tour Concierge'),

    // 自動返信メールに対する返信先
    'mail_reply_to'     => $getSetting('MAIL_REPLY_TO', 't1738315@gmail.com'),

    // ブランド名
    'brand_name'        => $getSetting('BRAND_NAME', 'Japan Inbound Tour Guides'),

    // タイムゾーン
    'timezone'          => $getSetting('APP_TIMEZONE', 'Asia/Tokyo'),

    // 受付ログ保存ディレクトリ（.htaccessで外部アクセス禁止）
    'data_dir'          => __DIR__ . '/data',

    // 連続送信抑止の最小間隔（秒）
    'rate_limit_seconds' => 30,

    // PDF言語の選択肢（ホワイトリスト）
    'language_options'  => [
        'English'                       => 'English',
        'Traditional Chinese'           => '繁體中文 (Traditional Chinese)',
        'Simplified Chinese'            => '简体中文 (Simplified Chinese)',
        'Korean'                        => '한국어 (Korean)',
        'Spanish'                       => 'Español (Spanish)',
        'French'                        => 'Français (French)',
        'Japanese'                      => 'Japanese (日本語)',
        'Other'                         => 'Other (please specify)',
    ],
];
