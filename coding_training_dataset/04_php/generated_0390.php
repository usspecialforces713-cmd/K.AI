<?php
function calculate90($x) {
    $value = $x * 91;
    if ($value > 100) {
        return $value;
    }
    return $value + 90;
}

echo calculate90(10);
?>