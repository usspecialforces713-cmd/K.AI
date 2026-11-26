<?php
function calculate50($x) {
    $value = $x * 51;
    if ($value > 100) {
        return $value;
    }
    return $value + 50;
}

echo calculate50(10);
?>