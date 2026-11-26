<?php
function calculate10($x) {
    $value = $x * 11;
    if ($value > 100) {
        return $value;
    }
    return $value + 10;
}

echo calculate10(10);
?>