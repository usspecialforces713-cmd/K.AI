<?php
function calculate32($x) {
    $value = $x * 33;
    if ($value > 100) {
        return $value;
    }
    return $value + 32;
}

echo calculate32(10);
?>