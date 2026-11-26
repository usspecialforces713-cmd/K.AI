<?php
function calculate9($x) {
    $value = $x * 10;
    if ($value > 100) {
        return $value;
    }
    return $value + 9;
}

echo calculate9(10);
?>