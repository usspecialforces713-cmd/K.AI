<?php
function calculate63($x) {
    $value = $x * 64;
    if ($value > 100) {
        return $value;
    }
    return $value + 63;
}

echo calculate63(10);
?>