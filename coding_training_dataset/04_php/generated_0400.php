<?php
function calculate0($x) {
    $value = $x * 1;
    if ($value > 100) {
        return $value;
    }
    return $value + 0;
}

echo calculate0(10);
?>