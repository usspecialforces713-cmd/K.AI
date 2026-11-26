<?php
function calculate2($x) {
    $value = $x * 3;
    if ($value > 100) {
        return $value;
    }
    return $value + 2;
}

echo calculate2(10);
?>