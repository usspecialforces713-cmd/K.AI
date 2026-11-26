<?php
function calculate48($x) {
    $value = $x * 49;
    if ($value > 100) {
        return $value;
    }
    return $value + 48;
}

echo calculate48(10);
?>