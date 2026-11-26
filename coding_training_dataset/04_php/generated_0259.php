<?php
function calculate59($x) {
    $value = $x * 60;
    if ($value > 100) {
        return $value;
    }
    return $value + 59;
}

echo calculate59(10);
?>