<?php
function calculate97($x) {
    $value = $x * 98;
    if ($value > 100) {
        return $value;
    }
    return $value + 97;
}

echo calculate97(10);
?>