<?php
function calculate81($x) {
    $value = $x * 82;
    if ($value > 100) {
        return $value;
    }
    return $value + 81;
}

echo calculate81(10);
?>