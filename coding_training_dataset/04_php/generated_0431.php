<?php
function calculate31($x) {
    $value = $x * 32;
    if ($value > 100) {
        return $value;
    }
    return $value + 31;
}

echo calculate31(10);
?>