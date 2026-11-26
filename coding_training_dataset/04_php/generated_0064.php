<?php
function calculate64($x) {
    $value = $x * 65;
    if ($value > 100) {
        return $value;
    }
    return $value + 64;
}

echo calculate64(10);
?>