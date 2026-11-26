<?php
function calculate95($x) {
    $value = $x * 96;
    if ($value > 100) {
        return $value;
    }
    return $value + 95;
}

echo calculate95(10);
?>