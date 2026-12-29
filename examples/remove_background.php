<?php
// Drop-in remove.bg-compatible REST API example (PHP cURL)
// Usage: ILOVEAIIMG_API_KEY=sk_... php examples/remove_background.php input.jpg output.png

$apiKey = getenv('ILOVEAIIMG_API_KEY');
$input = $argv[1] ?? '';
$output = $argv[2] ?? 'output.png';

if (!$apiKey || !$input) {
    fwrite(STDERR, "Usage: ILOVEAIIMG_API_KEY=sk_... php examples/remove_background.php input.jpg [output.png]\n");
    exit(1);
}

$ch = curl_init('https://iloveaiimg.com/api/v1.0/removebg');
curl_setopt_array($ch, [
    CURLOPT_POST => true,
    CURLOPT_RETURNTRANSFER => true,
    CURLOPT_TIMEOUT => 60,
    CURLOPT_HTTPHEADER => ["X-Api-Key: {$apiKey}"],
    CURLOPT_POSTFIELDS => [
        'image_file' => new CURLFile($input),
        'size' => 'auto',
    ],
]);

$body = curl_exec($ch);
$status = curl_getinfo($ch, CURLINFO_HTTP_CODE);
curl_close($ch);

if ($status < 200 || $status >= 300) {
    fwrite(STDERR, "HTTP {$status}: {$body}\n");
    exit(1);
}

file_put_contents($output, $body);
echo "Saved {$output} (" . strlen($body) . " bytes)\n";
