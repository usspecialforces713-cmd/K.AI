<?php
function calculate6($x) {
    $value = $x * 7;
    if ($value > 100) {
        return $value;
    }
    return $value + 6;
}

echo calculate6(10);
?>