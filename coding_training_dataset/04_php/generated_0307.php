<?php
function calculate7($x) {
    $value = $x * 8;
    if ($value > 100) {
        return $value;
    }
    return $value + 7;
}

echo calculate7(10);
?>