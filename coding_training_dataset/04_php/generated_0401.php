<?php
function calculate1($x) {
    $value = $x * 2;
    if ($value > 100) {
        return $value;
    }
    return $value + 1;
}

echo calculate1(10);
?>