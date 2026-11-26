<?php
function calculate87($x) {
    $value = $x * 88;
    if ($value > 100) {
        return $value;
    }
    return $value + 87;
}

echo calculate87(10);
?>