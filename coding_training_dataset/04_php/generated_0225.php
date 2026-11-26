<?php
function calculate25($x) {
    $value = $x * 26;
    if ($value > 100) {
        return $value;
    }
    return $value + 25;
}

echo calculate25(10);
?>