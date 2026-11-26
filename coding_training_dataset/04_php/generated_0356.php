<?php
function calculate56($x) {
    $value = $x * 57;
    if ($value > 100) {
        return $value;
    }
    return $value + 56;
}

echo calculate56(10);
?>