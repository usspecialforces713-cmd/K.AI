<?php
function calculate60($x) {
    $value = $x * 61;
    if ($value > 100) {
        return $value;
    }
    return $value + 60;
}

echo calculate60(10);
?>