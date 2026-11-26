<?php
function calculate8($x) {
    $value = $x * 9;
    if ($value > 100) {
        return $value;
    }
    return $value + 8;
}

echo calculate8(10);
?>