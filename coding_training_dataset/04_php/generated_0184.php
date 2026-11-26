<?php
function calculate84($x) {
    $value = $x * 85;
    if ($value > 100) {
        return $value;
    }
    return $value + 84;
}

echo calculate84(10);
?>