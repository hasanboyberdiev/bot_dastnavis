<?php
$uri = $_SERVER['REQUEST_URI'] ?? '/';
$target = 'http://127.0.0.1:8000' . $uri;
$method = $_SERVER['REQUEST_METHOD'] ?? 'GET';

$ch = curl_init($target);
curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
curl_setopt($ch, CURLOPT_HEADER, true);
curl_setopt($ch, CURLOPT_CUSTOMREQUEST, $method);
curl_setopt($ch, CURLOPT_TIMEOUT, 120);
curl_setopt($ch, CURLOPT_FOLLOWLOCATION, false);

$allHeaders = function_exists('getallheaders') ? array_change_key_case(getallheaders(), CASE_LOWER) : [];
$initData = $_SERVER['HTTP_X_TELEGRAM_INIT_DATA'] ?? ($allHeaders['x-telegram-init-data'] ?? '');

$headers = ['Host: dastnavis.dcn.tj', 'X-Forwarded-Proto: https'];
if ($initData !== '') {
    $headers[] = 'X-Telegram-Init-Data: ' . $initData;
}
if (!empty($_SERVER['HTTP_COOKIE'])) {
    $headers[] = 'Cookie: ' . $_SERVER['HTTP_COOKIE'];
}

if ($method === 'POST' || $method === 'PUT' || $method === 'PATCH') {
    if (!empty($_POST) || !empty($_FILES)) {
        $postData = $_POST;
        foreach ($_FILES as $key => $file) {
            if (!empty($file['tmp_name']) && is_uploaded_file($file['tmp_name'])) {
                $postData[$key] = new CURLFile($file['tmp_name'], $file['type'] ?? 'application/octet-stream', $file['name'] ?? 'file');
            }
        }
        curl_setopt($ch, CURLOPT_POSTFIELDS, $postData);
    } else {
        $rawBody = file_get_contents('php://input');
        curl_setopt($ch, CURLOPT_POSTFIELDS, $rawBody);
        if (!empty($_SERVER['CONTENT_TYPE'])) {
            $headers[] = 'Content-Type: ' . $_SERVER['CONTENT_TYPE'];
        }
    }
}

curl_setopt($ch, CURLOPT_HTTPHEADER, $headers);
$response = curl_exec($ch);
if ($response === false) {
    http_response_code(502);
    echo 'Django backend unavailable: ' . curl_error($ch);
    exit;
}

$headerSize = curl_getinfo($ch, CURLINFO_HEADER_SIZE);
$statusCode = curl_getinfo($ch, CURLINFO_HTTP_CODE);
$respHeaders = substr($response, 0, $headerSize);
$respBody = substr($response, $headerSize);
curl_close($ch);

http_response_code($statusCode);
foreach (explode("\r\n", $respHeaders) as $line) {
    if (stripos($line, 'Content-Type:') === 0 || stripos($line, 'Content-Disposition:') === 0 || stripos($line, 'Location:') === 0) {
        header($line, true);
    }
}
echo $respBody;
